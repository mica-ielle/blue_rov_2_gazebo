# Redirige le port 10000 de Windows (Wi-Fi) vers Ubuntu (WSL), pour que l'autre PC (Unity) se connecte.
# A relancer apres un redemarrage du PC ou de WSL (l'adresse de WSL change). Demande les droits administrateur.
$ip = (wsl -d Ubuntu -- hostname -I).Trim().Split(' ')[0]
if (-not $ip) { Write-Host "WSL ne repond pas : lance d'abord Ubuntu."; exit 1 }
$cmd = "netsh interface portproxy delete v4tov4 listenaddress=0.0.0.0 listenport=10000 | Out-Null; " +
       "netsh interface portproxy add v4tov4 listenaddress=0.0.0.0 listenport=10000 connectaddress=$ip connectport=10000"
Start-Process powershell -Verb RunAs -ArgumentList '-NoProfile', '-Command', $cmd -Wait
netsh interface portproxy show v4tov4
$wifi = (Get-NetIPAddress -AddressFamily IPv4 -InterfaceAlias 'Wi-Fi' -ErrorAction SilentlyContinue).IPAddress
Write-Host "Unity (autre PC) : ROS IP = $wifi, port 10000, protocole ROS2"
