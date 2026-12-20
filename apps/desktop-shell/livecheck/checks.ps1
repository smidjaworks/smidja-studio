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
    if (@($kept.games).Count -ne 0) { throw "windows.json still says $($kept.games)" }
}
