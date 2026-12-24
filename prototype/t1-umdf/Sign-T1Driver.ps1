[CmdletBinding()]
param(
    [ValidateSet('x64', 'ARM64')][string]$Architecture = 'x64',
    [ValidateSet('Debug', 'Release')][string]$Configuration = 'Release',
    [string]$CertificateThumbprint,
    [string]$Subject = 'CN=T1 DFRDisplay UMDF Development',
    [string]$KitRoot = "${env:ProgramFiles(x86)}\Windows Kits\10",
    [string]$KitVersion = '10.0.28000.0',
    [switch]$RemoveCertificate
)
$ErrorActionPreference = 'Stop'

# Signs the T1 UMDF prototype package with a self-signed development certificate.
# The certificate is created in CurrentUser\My and exported next to the package.
# Nothing is added to machine trust stores and no driver is installed here.
# To uninstall later: run with -RemoveCertificate, then
#   certutil -delstore Root  <thumbprint>   (elevated; only if you added it)
#   certutil -delstore TrustedPublisher <thumbprint> (elevated; only if you added it)

function Invoke-Checked([string]$Executable, [string[]]$Arguments) {
    & $Executable @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Executable failed with exit code $LASTEXITCODE" }
}

$package = Join-Path $PSScriptRoot "build\DFRDisplayUmdf\$Architecture\$Configuration"
$dll = Join-Path $package 'DFRDisplayUmdf.dll'
if (!(Test-Path -LiteralPath $dll)) { throw 'Build the driver package first (build-t1-umdf.cmd).' }

$signtool = Join-Path $KitRoot "bin\$KitVersion\x64\signtool.exe"
$inf2cat = Join-Path $KitRoot "bin\$KitVersion\x86\Inf2Cat.exe"
foreach ($tool in @($signtool, $inf2cat)) {
    if (!(Test-Path -LiteralPath $tool)) { throw "Missing Windows SDK tool: $tool" }
}

if ($RemoveCertificate) {
    if (!$CertificateThumbprint) { throw 'Pass -CertificateThumbprint together with -RemoveCertificate.' }
    $old = Get-Item -LiteralPath "Cert:\CurrentUser\My\$CertificateThumbprint" -ErrorAction SilentlyContinue
    if ($old) {
        Remove-Item -LiteralPath "Cert:\CurrentUser\My\$CertificateThumbprint" -Force
        Write-Output "Removed certificate $CertificateThumbprint from CurrentUser\My."
    } else {
        Write-Output "Certificate $CertificateThumbprint not found in CurrentUser\My."
    }
    $cer = Join-Path $package 'T1DFRDisplay.cer'
    if (Test-Path -LiteralPath $cer) { Remove-Item -LiteralPath $cer -Force }
    return
}

if ($CertificateThumbprint) {
    $certificate = Get-Item -LiteralPath "Cert:\CurrentUser\My\$CertificateThumbprint"
} else {
    $existing = Get-ChildItem 'Cert:\CurrentUser\My' |
        Where-Object { $_.Subject -eq $Subject -and $_.HasPrivateKey -and $_.NotAfter -gt (Get-Date) } |
        Sort-Object NotAfter -Descending | Select-Object -First 1
    if ($existing) {
        $certificate = $existing
        Write-Output "Reusing existing certificate $($certificate.Thumbprint) ($Subject)."
    } else {
        # Use the legacy software KSP: New-SelfSignedCertificate's default
        # provider type is not registered on this machine (NTE_PROV_TYPE_NOT_DEF).
        $certificate = New-SelfSignedCertificate -Type CodeSigningCert `
            -Subject $Subject -CertStoreLocation 'Cert:\CurrentUser\My' `
            -KeyAlgorithm RSA -KeyLength 3072 -HashAlgorithm SHA256 `
            -Provider 'Microsoft Enhanced RSA and AES Cryptographic Provider' `
            -KeyExportPolicy Exportable `
            -NotAfter (Get-Date).AddYears(2)
        Write-Output "Created certificate $($certificate.Thumbprint) ($Subject)."
    }
}
if (!$certificate.HasPrivateKey) { throw 'The signing certificate needs a private key.' }

Export-Certificate -Cert $certificate -FilePath (Join-Path $package 'T1DFRDisplay.cer') | Out-Null

# 1. Sign the DLL (catalogs must be regenerated after this, because the DLL hash changes).
Invoke-Checked $signtool @('sign', '/fd', 'SHA256', '/s', 'My', '/sha1',
    $certificate.Thumbprint, $dll)

# 2. Regenerate catalog hashes for the signed DLL.
$os = if ($Architecture -eq 'ARM64') { '10_ARM64' } else { '10_X64' }
Invoke-Checked $inf2cat @("/driver:$package", "/os:$os", '/uselocaltime')

# 3. Sign the catalogs.
foreach ($catalog in Get-ChildItem -LiteralPath $package -Filter '*.cat') {
    Invoke-Checked $signtool @('sign', '/fd', 'SHA256', '/s', 'My',
        '/sha1', $certificate.Thumbprint, $catalog.FullName)
}

# 4. Verify every signature. The self-signed root is not in the machine trust
#    stores (by design), so /pa verification reports an untrusted-root error.
#    Use /r <subject> or temporarily trust T1DFRDisplay.cer for a full verify.
foreach ($file in @($dll) + (Get-ChildItem -LiteralPath $package -Filter '*.cat' | ForEach-Object FullName)) {
    Write-Output "--- $file"
    & $signtool verify /pa /v /r "T1 DFRDisplay UMDF Development" $file |
        Select-String -Pattern 'Successfully|Failed|Error|Issued to|Expires|SHA256 hash' | ForEach-Object Line
}

Write-Output ''
Write-Output "Signed package: $package"
Write-Output "Certificate thumbprint: $($certificate.Thumbprint)"
Write-Output 'NOT done by this script: machine trust (certutil -addstore) and driver installation (pnputil).'
