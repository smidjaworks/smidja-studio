/* Asset Workbench.exe: start the bundled Python on the desktop program, with no console.
 *
 * Runs  runtime\pythonw.exe -m asset_workbench.desktop <own arguments>  from the folder this
 * exe sits in, inside a job object that kills the child when this process goes, and waits for
 * it. The exe is what the shortcuts point at, what Task Manager names and what gets signed.
 */

#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <wchar.h>

#define TITLE L"Asset Workbench"
#define MODULE L" -m asset_workbench.desktop"

static int fail(const wchar_t *what) {
    wchar_t message[1024];
    _snwprintf(message, 1024, L"%ls (error %lu).\n\nReinstalling Asset Workbench should fix this.",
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

int WINAPI wWinMain(HINSTANCE instance, HINSTANCE previous, PWSTR ignored, int show) {
    wchar_t folder[MAX_PATH];
    DWORD length = GetModuleFileNameW(NULL, folder, MAX_PATH);
    if (length == 0 || length == MAX_PATH) return fail(L"Could not find where Asset Workbench is installed");
    wchar_t *slash = wcsrchr(folder, L'\\');
    if (slash == NULL) return fail(L"Could not find where Asset Workbench is installed");
    *slash = 0;

    wchar_t python[MAX_PATH + 32];
    _snwprintf(python, MAX_PATH + 32, L"%ls\\runtime\\pythonw.exe", folder);
    python[MAX_PATH + 31] = 0;
    if (GetFileAttributesW(python) == INVALID_FILE_ATTRIBUTES) return fail(L"The bundled Python is missing");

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
    return (int)code;
}
