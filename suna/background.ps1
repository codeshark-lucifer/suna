# Fixed UI Automation bridge. User input arrives as JSON, never PowerShell source.
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
$request = [Console]::ReadLine() | ConvertFrom-Json
$window = [System.Windows.Automation.AutomationElement]::FromHandle([IntPtr][long]$request.hwnd)
if (!$window -or $window.Current.ProcessId -ne $request.pid -or
    $window.Current.Name -cne $request.title) {
    throw 'The window changed. Refresh the window list and select it again.'
}
$condition = [System.Windows.Automation.Condition]::TrueCondition
$children = $window.FindAll([System.Windows.Automation.TreeScope]::Descendants, $condition)
$controls = @()
foreach ($item in $children) {
    $info = $item.Current
    if (!$info.IsEnabled -or $info.IsPassword -or $info.IsOffscreen) { continue }
    $kind = $info.ControlType.ProgrammaticName.Split('.')[-1]
    $pattern = $null
    $method = $null
    if ($kind -in 'Edit','Document') {
        if ($item.TryGetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern,[ref]$pattern) -and
            !$pattern.Current.IsReadOnly) { $method = 'type' }
    } elseif ($item.TryGetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern,[ref]$pattern)) {
        $method = 'click'
    } elseif ($item.TryGetCurrentPattern([System.Windows.Automation.TogglePattern]::Pattern,[ref]$pattern)) {
        $method = 'toggle'
    } elseif ($item.TryGetCurrentPattern([System.Windows.Automation.SelectionItemPattern]::Pattern,[ref]$pattern)) {
        $method = 'select'
    }
    if (!$method) { continue }
    $id = $item.GetRuntimeId() -join '.'
    $label = $info.Name
    if (!$label) { $label = $info.AutomationId }
    if (!$label) { $label = $kind }
    if ($request.operation -eq 'list') {
        $controls += [PSCustomObject]@{id=$id; label=$label; method=$method; kind=$kind}
        if ($controls.Count -ge 150) { break }
    } elseif ($id -ceq $request.id -and $label -ceq $request.label -and
              $method -ceq $request.method -and $kind -ceq $request.kind) {
        # Wait for the parent to confirm this still belongs to the active request.
        [Console]::WriteLine('ready')
        if ([Console]::ReadLine() -cne 'execute') { exit 1 }
        switch ($method) {
            'type' {
                $newValue = $pattern.Current.Value + [string]$request.text
                $pattern.SetValue($newValue)
                if ($pattern.Current.Value -cne $newValue) { throw 'Text could not be verified.' }
            }
            'click' { $pattern.Invoke() }
            'toggle' { $pattern.Toggle() }
            'select' { $pattern.Select() }
        }
        [Console]::WriteLine('ok')
        exit 0
    }
}
if ($request.operation -ne 'list') { throw 'The selected control changed. List controls again.' }
ConvertTo-Json -InputObject $controls -Compress
