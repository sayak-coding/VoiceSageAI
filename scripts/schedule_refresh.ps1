# Creates (or replaces) a Windows scheduled task that refreshes the VoiceSageAI data every day.
#   .\scripts\schedule_refresh.ps1                 # every day at 06:00
#   .\scripts\schedule_refresh.ps1 -Time 18:30     # another time
#   .\scripts\schedule_refresh.ps1 -Remove         # delete the task again
# The task runs scripts\refresh_data.bat as you, while you are signed in. Check it with:
#   schtasks /Query /TN "VoiceSageAI Daily Refresh" /V /FO LIST
param(
    [string]$Time = "06:00",
    [string]$Name = "VoiceSageAI Daily Refresh",
    [switch]$Remove
)
if ($Remove) {
    schtasks /Delete /TN $Name /F
    exit $LASTEXITCODE
}
$bat = Join-Path $PSScriptRoot "refresh_data.bat"
if (-not (Test-Path $bat)) { Write-Error "Cannot find $bat"; exit 1 }
schtasks /Create /TN $Name /TR "`"$bat`"" /SC DAILY /ST $Time /F
if ($LASTEXITCODE -eq 0) { Write-Host "Done. The data will be refreshed every day at $Time (log: data\refresh_task.log)." }
