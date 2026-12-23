# The window's checks, in order: what only a real Windows can show. Names are the English interface's.
# A page's menu closes when UI Automation presses its item, so a check goes by buttons.

New-Item -ItemType Directory C:\games\fox-run, C:\games\moss-cave, C:\games\footage | Out-Null
Set-Content C:\games\fox-run\project.godot "config_version=5`n[application]`nconfig/name=`"Fox Run`""
Set-Content C:\games\footage\walk.mp4 'not a video'
Set-Content C:\games\footage\notes.txt 'not offered'

Step 'the window shows the landing page' {
    Wait-For 'the landing page' { Find-Control 'from footage' -Start } 60 | Out-Null
}

Step 'a door opens the folder window of Windows' {
    Press 'from an idea' -Start
    $window = Wait-For 'the file window' { Get-FileWindow }
    if ($window.Current.Name -ne 'open a game') { throw "its title is '$($window.Current.Name)'" }
    if (-not (Get-FileControl 'Button' '1')) { throw 'it has no button to pick with' }
    $where = Wait-For 'the folder it is at' { Find-Control 'Address:' -Start -under $window }
    if ($where.Current.Name -ne 'Address: Documents') { throw "the first time it opens at '$($where.Current.Name)', not in Documents" }
}

Step 'a cancel changes nothing' {
    Select-InFileWindow ''
    Start-Sleep 1
    if (Get-FileWindow) { throw 'a second window opened' }
}

Step 'a Godot project picked is asked about its gitignore first' {
    Press 'from footage' -Start
    Wait-For 'the file window' { Get-FileWindow } | Out-Null
    Select-InFileWindow 'C:\games\fox-run'
    Wait-For 'the question' { Find-Control 'open game' } | Out-Null
    if (Test-Path C:\games\fox-run\.gitignore) { throw 'the .gitignore was written before the yes' }
}

Step 'and opens on the build steps, as the footage door says' {
    Press 'open game'
    Wait-For 'the .gitignore' { Test-Path C:\games\fox-run\.gitignore } | Out-Null
    Wait-For 'the frames start page' { Find-Control 'from a video' } | Out-Null
}

Step 'choose files offers the videos of a folder and nothing else' {
    Press 'from a video'
    Press 'choose files' -Start
    Wait-For 'the file window' { Get-FileWindow } | Out-Null
    Set-FilePath 'C:\games\footage'
    Press-FileButton '1' # goes into the folder
    Wait-For 'the video' { Find-Control 'walk' -Start -under (Get-FileWindow) } | Out-Null
    if (Find-Control 'notes' -Start -under (Get-FileWindow)) { throw 'a text file is offered' }
}

Step 'the video picked is the path in the field' {
    Select-InFileWindow 'C:\games\footage\walk.mp4'
    Wait-For 'the path in the field' {
        $value = $null
        $A::RootElement.FindAll($Below, (Get-Condition $A::ControlTypeProperty ([System.Windows.Automation.ControlType]::Edit))) | Where-Object {
            $_.TryGetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern, [ref]$value) -and $value.Current.Value -eq 'C:\games\footage\walk.mp4'
        }
    } | Out-Null
}

# The first window opened fox-run in itself, so its page is fox-run's own address (ADR 0009).
function Get-GameId([string] $folder) {
    $game = (Invoke-RestMethod "$Base/projects.json").entries | Where-Object { $_.path -like "*$folder" } | Select-Object -First 1
    if (-not $game) { throw "$folder is not listed" }
    $game.id
}

Step 'the first window became the game it opened' {
    $fox = Get-GameId 'fox-run'
    $script:FirstPage = "/games/$fox/(#.*)?$"
    Wait-For 'fox-run''s page' { Get-Pages | Where-Object { $_.url -match $script:FirstPage } } | Out-Null
}

Step 'another game opens in a window of its own, once' {
    $added = Invoke-RestMethod -Method Post "$Base/projects/add" -ContentType 'application/json' -Body (@{ path = 'C:\games\moss-cave' } | ConvertTo-Json)
    $script:Game = $added.id
    $before = (Get-ShellWindows).Count
    Invoke-InPage $script:FirstPage "chrome.webview.postMessage('game:open:$($script:Game)')"
    Wait-For 'the game''s window' { (Get-ShellWindows).Count -eq $before + 1 } | Out-Null
    Wait-For 'its page' { Get-Pages | Where-Object { $_.url -match "/games/$($script:Game)/(#.*)?$" } } | Out-Null
    Invoke-InPage $script:FirstPage "chrome.webview.postMessage('game:open:$($script:Game)')"
    Start-Sleep 2
    if ((Get-ShellWindows).Count -ne $before + 1) { throw 'a second window for the same game' }
    $kept = Get-Content -Raw C:\home\windows.json | ConvertFrom-Json
    if (@($kept.games) -notcontains $script:Game) { throw "windows.json says $($kept.games)" }
}

Step 'closing the game''s window leaves the first' {
    $before = (Get-ShellWindows).Count
    Invoke-InPage "/games/$($script:Game)/(#.*)?$" "chrome.webview.postMessage('window:close')"
    Wait-For 'the window gone' { (Get-ShellWindows).Count -eq $before - 1 } | Out-Null
    $kept = Get-Content -Raw C:\home\windows.json | ConvertFrom-Json
    # The first window became fox-run's by itself, which its page tells the window.
    $fox = Get-GameId 'fox-run'
    if (@($kept.games).Count -ne 1 -or @($kept.games)[0] -ne $fox) { throw "windows.json says '$($kept.games)', not $fox" }
}

# What the Godot addon does: starts the program again with --open and --find.
function Open-FromGodot([string] $folder, [string] $file) {
    $asked = @('--open', $folder)
    if ($file) { $asked += '--find', $file }
    Start-Process C:\window\shell.exe -ArgumentList $asked | Out-Null
}

Step 'the home says where the program is' {
    $app = Get-Content -Raw C:\home\desktop-app.json | ConvertFrom-Json
    if ($app.exe -ne 'C:\window\shell.exe' -or -not $app.version) { throw "it says $app" }
}

Step 'a second start opens a project not listed yet, on the file' {
    New-Item -ItemType Directory C:\games\owl-den | Out-Null
    Set-Content C:\games\owl-den\project.godot 'config_version=5'
    $before = (Get-ShellWindows).Count
    Open-FromGodot 'C:\games\owl-den' 'res://art/owl.tres'
    Wait-For 'the game''s window' { (Get-ShellWindows).Count -eq $before + 1 } | Out-Null
    $script:Owl = Get-GameId 'owl-den'
    Wait-For 'its Godot tab' { Get-Pages | Where-Object { $_.url -match "/games/$($script:Owl)/#/game\?tab=godot" } } | Out-Null
    if (Test-Path C:\games\owl-den\.gitignore) { throw 'the .gitignore was written without asking' }
}

Step 'another file moves that window''s page without loading it again' {
    $before = (Get-ShellWindows).Count
    $page = "/games/$($script:Owl)/(#.*)?$"
    # A page loaded again would have lost this listener.
    # DevTools lists a title as HTML, its & as &amp;.
    Invoke-InPage $page "addEventListener('hashchange', (event) => { document.title = 'heard ' + event.newURL; })"
    Open-FromGodot 'C:\games\owl-den' 'res://art/owlet.tres'
    Wait-For 'the page to hear it' { Get-Pages | Where-Object { $_.title -like 'heard *#/game?tab=godot&*find=res%3A%2F%2Fart%2Fowlet.tres' } } | Out-Null
    if ((Get-ShellWindows).Count -ne $before) { throw 'it opened another window' }
}

Step 'a game its window''s page opened by itself is found there' {
    $before = (Get-ShellWindows).Count
    Open-FromGodot 'C:\games\fox-run' 'res://art/fox.tres'
    $fox = Get-GameId 'fox-run'
    Wait-For 'its Godot tab' { Get-Pages | Where-Object { $_.url -match "/games/$fox/#/game\?tab=godot" } } | Out-Null
    if ((Get-ShellWindows).Count -ne $before) { throw 'it opened another window' }
}

Step 'a folder that is no Godot project is not listed' {
    $before = (Get-ShellWindows).Count
    Open-FromGodot 'C:\games\footage' ''
    Start-Sleep 3
    if ((Invoke-RestMethod "$Base/projects.json").entries | Where-Object { $_.path -like '*footage' }) { throw 'it is listed' }
    if ((Get-ShellWindows).Count -ne $before) { throw 'a window opened for it' }
}
