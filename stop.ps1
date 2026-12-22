Invoke-RestMethod http://127.0.0.1:8742/api/shutdown -Method Post -Headers @{'x-local'='1'} -ContentType application/json -Body '{}'
