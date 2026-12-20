# What is on the sandbox's screen: controls found by their accessible names through UI Automation
# (the window's, its web view's and Windows' own dialogs'), pressed and filled in, and pictures.

Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes, System.Drawing, System.Windows.Forms
Add-Type @'
using System;
using System.Runtime.InteropServices;
public static class Win {
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern IntPtr SendMessage(IntPtr h, uint message, IntPtr w, string l);
    [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h, uint message, IntPtr w, IntPtr l);
}
'@
$A = [System.Windows.Automation.AutomationElement]
$Below = [System.Windows.Automation.TreeScope]::Descendants

function Get-Condition($property, $value) { New-Object System.Windows.Automation.PropertyCondition($property, $value) }

# The control called $name (the whole name, or its start with -Start), under $under or anywhere.
function Find-Control([string] $name, [switch] $Start, $under = $A::RootElement) {
    if (-not $Start) { return $under.FindFirst($Below, (Get-Condition $A::NameProperty $name)) }
    $all = $under.FindAll($Below, (Get-Condition $A::IsControlElementProperty $true))
    return $all | Where-Object { $_.Current.Name.StartsWith($name) } | Select-Object -First 1
}

function Invoke-Control($control) {
    $pattern = $null
    # A button that opens a menu can be expanded; invoking one fails.
    if ($control.TryGetCurrentPattern([System.Windows.Automation.ExpandCollapsePattern]::Pattern, [ref]$pattern)) { $pattern.Expand(); return }
    if ($control.TryGetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern, [ref]$pattern)) { $pattern.Invoke(); return }
    throw "'$($control.Current.Name)' cannot be pressed"
}

function Press([string] $name, [switch] $Start) {
    Invoke-Control (Wait-For "control '$name'" { Find-Control $name -Start:$Start })
}

# Windows' own file window (class #32770), or $null.
function Get-FileWindow { $A::RootElement.FindFirst($Below, (Get-Condition $A::ClassNameProperty '#32770')) }

# One of its own controls, by its window class and id: an item of the folder shown may have the same id.
function Get-FileControl([string] $class, [string] $id) {
    $both = New-Object System.Windows.Automation.AndCondition((Get-Condition $A::ClassNameProperty $class), (Get-Condition $A::AutomationIdProperty $id))
    return (Get-FileWindow).FindFirst($Below, $both)
}

# Its button and path box are plain Win32 controls, which UI Automation finds here but cannot press
# or fill in, so they are told by message: BM_CLICK (0x00F5) and WM_SETTEXT (0x000C).
function Get-Handle($control) { [IntPtr]$control.Current.NativeWindowHandle }

function Set-FilePath([string] $path) {
    $field = Wait-For 'the path field' { foreach ($id in '1152', '1148') { $f = Get-FileControl 'Edit' $id; if ($f) { return $f } } }
    [void][Win]::SendMessage((Get-Handle $field), 0x000C, [IntPtr]::Zero, $path)
}

# '1' picks (or goes into the folder typed), '2' cancels.
function Press-FileButton([string] $id) {
    [void][Win]::PostMessage((Get-Handle (Get-FileControl 'Button' $id)), 0x00F5, [IntPtr]::Zero, [IntPtr]::Zero)
}

# Picks $path in the file window, or cancels it when there is none, and waits for it to close.
function Select-InFileWindow([string] $path) {
    if ($path) { Set-FilePath $path; Press-FileButton '1' } else { Press-FileButton '2' }
    Wait-For 'the file window closed' { -not (Get-FileWindow) } | Out-Null
}

function Save-Screen([string] $path) {
    $screen = [System.Windows.Forms.SystemInformation]::VirtualScreen
    $picture = New-Object System.Drawing.Bitmap($screen.Width, $screen.Height)
    $graphics = [System.Drawing.Graphics]::FromImage($picture)
    try { $graphics.CopyFromScreen($screen.Left, $screen.Top, 0, 0, $picture.Size); $picture.Save($path) }
    finally { $graphics.Dispose(); $picture.Dispose() }
}

# Every control there is, for a failed step: its kind, name, class and id.
function Save-Tree([string] $path) {
    $all = $A::RootElement.FindAll($Below, (Get-Condition $A::IsControlElementProperty $true))
    $lines = $all | ForEach-Object { $c = $_.Current; "$($c.ControlType.ProgrammaticName) '$($c.Name)' $($c.ClassName) #$($c.AutomationId)" }
    [System.IO.File]::WriteAllLines($path, [string[]]$lines)
}

# The shell's own windows (top-level, titled Smidja Studio), each a game's or the games window.
function Get-ShellWindows {
    @($A::RootElement.FindAll([System.Windows.Automation.TreeScope]::Children, (Get-Condition $A::NameProperty 'Smidja Studio')))
}

# The pages the windows show, over their DevTools port. (Invoke-RestMethod hands a JSON list on
# as one object; assigned, it is the list.)
function Get-Pages {
    $all = Invoke-RestMethod "http://127.0.0.1:$DevtoolsPort/json"
    $all | Where-Object { $_.type -eq 'page' }
}

# Runs $script in the page whose address matches $address, a pattern (over the window's DevTools
# port), as that page: what it posts through chrome.webview is heard as that window's.
function Invoke-InPage([string] $address, [string] $script) {
    $page = Get-Pages | Where-Object { $_.url -match $address } | Select-Object -First 1
    if (-not $page) { throw "no page at $address" }
    $socket = New-Object System.Net.WebSockets.ClientWebSocket
    $none = [System.Threading.CancellationToken]::None
    try {
        $socket.ConnectAsync([Uri]$page.webSocketDebuggerUrl, $none).Wait()
        $ask = @{ id = 1; method = 'Runtime.evaluate'; params = @{ expression = $script } } | ConvertTo-Json -Compress
        $bytes = [System.Text.Encoding]::UTF8.GetBytes($ask)
        $socket.SendAsync((New-Object 'System.ArraySegment[byte]' (, $bytes)), 'Text', $true, $none).Wait()
        $answer = New-Object byte[] 65536
        $socket.ReceiveAsync((New-Object 'System.ArraySegment[byte]' (, $answer)), $none).Wait()
    } finally { $socket.Dispose() }
}
