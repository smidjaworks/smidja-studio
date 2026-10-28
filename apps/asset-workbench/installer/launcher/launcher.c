/* Smidja Studio.exe: start the bundled Python on the desktop program, with no console.
 *
 * Runs  runtime\pythonw.exe -m asset_workbench.desktop <own arguments>  from the folder this
 * exe sits in, inside a job object that kills the child when this process goes, and waits for
 * it. The exe is what the shortcuts point at, what Task Manager names and what gets signed.
 *
 * An update: the server downloads the new setup into <home>\updates\, names it in
 * updates\pending.txt and exits with EXIT_UPDATE; this exe then starts that setup, quiet and
 * told to start Smidja Studio again, and leaves. The setup has to outlive the app it replaces,
 * which a child of the server cannot do inside a job that kills on close.
 */

#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <wchar.h>

#define TITLE L"Smidja Studio"
#define MODULE L" -m asset_workbench.desktop"
/* asset_workbench.services.updates.EXIT_UPDATE */
#define EXIT_UPDATE 75
#define SETUP_PREFIX L"SmidjaStudio-Setup-"

static int fail(const wchar_t *what) {
    wchar_t message[1024];
    _snwprintf(message, 1024, L"%ls (error %lu).\n\nReinstalling Smidja Studio should fix this.",
               what, GetLastError());
    message[1023] = 0;
    MessageBoxW(NULL, message, TITLE, MB_OK | MB_ICONERROR);
    return 1;
}

/* What follows the program name on the command line, quoted or not. */
static const wchar_t *arguments(const wchar_t *line) {
    if (*line == L'"') {
        for (line++; *line && *line != L'"'; line++) {}
        if (*line) line++;
    } else {
        for (; *line && *line != L' ' && *line != L'\t'; line++) {}
    }
    for (; *line == L' ' || *line == L'\t'; line++) {}
    return line;
}

/* The workbench home, as settings.home() has it: ASSET_WORKBENCH_HOME, else ~\.asset-workbench. */
static BOOL home(wchar_t *out, DWORD size) {
    DWORD n = GetEnvironmentVariableW(L"ASSET_WORKBENCH_HOME", out, size);
    if (n > 0 && n < size) return TRUE;
    n = GetEnvironmentVariableW(L"USERPROFILE", out, size);
    if (n == 0 || n + 20 >= size) return FALSE;
    wcscat(out, L"\\.asset-workbench");
    return TRUE;
}

/* Start the setup updates\pending.txt names: only a SmidjaStudio-Setup-*.exe in updates\. */
static int run_update(void) {
    wchar_t folder[MAX_PATH];
    if (!home(folder, MAX_PATH - 64)) return fail(L"Could not find the workbench home for the update");
    wcscat(folder, L"\\updates");
    wchar_t pending[MAX_PATH + 16];
    _snwprintf(pending, MAX_PATH + 16, L"%ls\\pending.txt", folder);
    pending[MAX_PATH + 15] = 0;

    char raw[128] = {0};
    DWORD got = 0;
    HANDLE file = CreateFileW(pending, GENERIC_READ, 0, NULL, OPEN_EXISTING, 0, NULL);
    if (file == INVALID_HANDLE_VALUE) return fail(L"The update names no setup");
    ReadFile(file, raw, sizeof raw - 1, &got, NULL);
    CloseHandle(file);
    DeleteFileW(pending);

    /* A plain file name, nothing that could reach outside updates\ or add an argument. */
    wchar_t name[128] = {0};
    for (DWORD i = 0; i < got && i < 127 && raw[i] != '\r' && raw[i] != '\n'; i++) {
        char c = raw[i];
        BOOL plain = (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') ||
                     c == '.' || c == '-' || c == '_' || c == '+';
        if (!plain) return fail(L"The update names a setup this will not start");
        name[i] = (wchar_t)c;
    }
    size_t length = wcslen(name);
    if (wcsncmp(name, SETUP_PREFIX, wcslen(SETUP_PREFIX)) != 0 || length < 5 ||
        wcscmp(name + length - 4, L".exe") != 0 || wcsstr(name, L"..") != NULL) {
        return fail(L"The update names a setup this will not start");
    }

    wchar_t setup[MAX_PATH + 160];
    _snwprintf(setup, MAX_PATH + 160, L"%ls\\%ls", folder, name);
    setup[MAX_PATH + 159] = 0;
    wchar_t command[2 * MAX_PATH + 512];
    _snwprintf(command, 2 * MAX_PATH + 512,
               L"\"%ls\" /SILENT /SUPPRESSMSGBOXES /NORESTART /CLOSEAPPLICATIONS /relaunch=yes /LOG=\"%ls.log\"",
               setup, setup);
    command[2 * MAX_PATH + 511] = 0;

    STARTUPINFOW startup = {sizeof startup};
    PROCESS_INFORMATION child;
    if (!CreateProcessW(setup, command, NULL, NULL, FALSE, 0, NULL, folder, &startup, &child)) {
        return fail(L"Could not start the update's setup");
    }
    CloseHandle(child.hThread);
    CloseHandle(child.hProcess);
    return 0;
}

int WINAPI wWinMain(HINSTANCE instance, HINSTANCE previous, PWSTR ignored, int show) {
    wchar_t folder[MAX_PATH];
    DWORD length = GetModuleFileNameW(NULL, folder, MAX_PATH);
    if (length == 0 || length == MAX_PATH) return fail(L"Could not find where Smidja Studio is installed");
    wchar_t *slash = wcsrchr(folder, L'\\');
    if (slash == NULL) return fail(L"Could not find where Smidja Studio is installed");
    *slash = 0;

    wchar_t python[MAX_PATH + 32];
    _snwprintf(python, MAX_PATH + 32, L"%ls\\runtime\\pythonw.exe", folder);
    python[MAX_PATH + 31] = 0;
    if (GetFileAttributesW(python) == INVALID_FILE_ATTRIBUTES) return fail(L"The bundled Python is missing");

    /* The server asks for an update by exiting with EXIT_UPDATE, which only this exe answers. */
    SetEnvironmentVariableW(L"SMIDJA_LAUNCHER", L"1");

    const wchar_t *rest = arguments(GetCommandLineW());
    size_t size = wcslen(python) + wcslen(MODULE) + wcslen(rest) + 8;
    wchar_t *command = HeapAlloc(GetProcessHeap(), 0, size * sizeof(wchar_t));
    if (command == NULL) return fail(L"Out of memory");
    _snwprintf(command, size, L"\"%ls\"%ls%ls%ls", python, MODULE, *rest ? L" " : L"", rest);
    command[size - 1] = 0;

    /* The child dies with this process, so a killed launcher never leaves a server behind. */
    HANDLE job = CreateJobObjectW(NULL, NULL);
    JOBOBJECT_EXTENDED_LIMIT_INFORMATION limits = {0};
    limits.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
    if (job != NULL) {
        SetInformationJobObject(job, JobObjectExtendedLimitInformation, &limits, sizeof limits);
    }

    STARTUPINFOW startup = {sizeof startup};
    PROCESS_INFORMATION child;
    if (!CreateProcessW(python, command, NULL, NULL, FALSE, CREATE_SUSPENDED, NULL, NULL,
                        &startup, &child)) {
        return fail(L"Could not start the bundled Python");
    }
    if (job != NULL) AssignProcessToJobObject(job, child.hProcess);
    ResumeThread(child.hThread);
    CloseHandle(child.hThread);

    WaitForSingleObject(child.hProcess, INFINITE);
    DWORD code = 0;
    GetExitCodeProcess(child.hProcess, &code);
    CloseHandle(child.hProcess);
    if (code == EXIT_UPDATE) return run_update();
    return (int)code;
}
