$K6 = "C:\Program Files\k6\k6.exe"
$BaseUrl = "http://[::1]:5040"
$Out = Join-Path $PSScriptRoot "raw-results"
New-Item -ItemType Directory -Force -Path $Out | Out-Null

$scenarios = @(
  @{ Name = "pricing"; BaseUrl = "http://[::1]:5040"; VUs = @(1,10,50,100) },
  @{ Name = "offer"; BaseUrl = "http://localhost:5050"; VUs = @(1,10,50,100) },
  @{ Name = "search"; BaseUrl = "http://localhost:5065"; VUs = @(1,10,50,100) }
)

foreach ($scenario in $scenarios) {
  foreach ($vus in $scenario.VUs) {
    $runId = "RUN-20261122-$($scenario.Name)-$vus"
    $json = Join-Path $Out "$($scenario.Name)-$vus.json"
    $summary = Join-Path $Out "$($scenario.Name)-$vus-summary.json"
    & $K6 run --out "json=$json" --summary-export $summary `
      -e "TEST_RUN_ID=$runId" -e "SCENARIO=$($scenario.Name)" `
      -e "BASE_URL=$($scenario.BaseUrl)" -e "VUS=$vus" `
      -e "ITERATIONS=$($vus * 20)" `
      (Join-Path $PSScriptRoot "performance-k6.js")
  }
}
