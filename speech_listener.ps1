$ErrorActionPreference = 'Stop'
try {
    Add-Type -AssemblyName System.Speech
    $r = New-Object System.Speech.Recognition.SpeechRecognitionEngine
    $r.SetInputToDefaultAudioDevice()
    $r.LoadGrammar((New-Object System.Speech.Recognition.DictationGrammar))
    Register-ObjectEvent -InputObject $r -EventName SpeechDetected -SourceIdentifier heard | Out-Null
    Register-ObjectEvent -InputObject $r -EventName SpeechRecognized -SourceIdentifier recognized | Out-Null
    $r.RecognizeAsync([System.Speech.Recognition.RecognizeMode]::Multiple)
    [Console]::Out.WriteLine('ready')
    while ($true) {
        $e = Wait-Event -Timeout 1
        if ($null -eq $e) { continue }
        if ($e.SourceIdentifier -eq 'heard') { [Console]::Out.WriteLine('speech') }
        if ($e.SourceIdentifier -eq 'recognized') { $result = $e.SourceEventArgs.Result; if ($result.Confidence -ge 0.4) { [Console]::Out.WriteLine('text:' + $result.Text) } }
        Remove-Event -EventIdentifier $e.EventIdentifier
    }
    } catch {
        [Console]::Error.WriteLine($_.Exception.Message)
        exit 1
} finally { if ($r) { $r.Dispose() } }