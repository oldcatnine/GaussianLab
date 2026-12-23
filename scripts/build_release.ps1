param([string]$SourceCache = '', [string]$CudaRuntime = (Join-Path $env:LOCALAPPDATA 'GaussianLab\cuda-v2-dev'),
      [string]$PythonExecutable = '', [string]$SigningThumbprint, [string]$TimestampUrl)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path $PSScriptRoot -Parent
Set-Location -LiteralPath $projectRoot
$signRequested = $PSBoundParameters.ContainsKey('SigningThumbprint') -or $PSBoundParameters.ContainsKey('TimestampUrl')
if ($signRequested) {
    # 显式请求签名时缺少任一条件都要终止，避免误交付未签名文件。
    if ($SigningThumbprint -notmatch '\A[0-9a-fA-F]{40}\z') {
        throw 'SigningThumbprint 须为当前用户代码签名证书的 40 位十六进制指纹。'
    }
    $server = $TimestampUrl -as [uri]
    if (-not $server.IsAbsoluteUri -or -not $server.IsWellFormedOriginalString() -or $server.Scheme -ne 'https' -or
        -not $server.Host -or $server.UserInfo -or $server.Fragment) {
        throw 'TimestampUrl 须为不含账户信息和片段的 HTTPS 时间戳服务地址。'
    }
    $certificate = Get-Item -LiteralPath "Cert:\CurrentUser\My\$SigningThumbprint" -CodeSigningCert -ErrorAction Stop
    $now = Get-Date
    if (-not $certificate.HasPrivateKey -or $certificate.NotBefore -gt $now -or $certificate.NotAfter -lt $now -or
        $certificate.Subject -eq $certificate.Issuer) {
        throw '请指定在有效期内、具有私钥且由证书机构签发的代码签名证书。'
    }
    $signTool = (Get-Command signtool.exe -CommandType Application -ErrorAction Stop).Source
    $toolSignature = Get-AuthenticodeSignature -LiteralPath $signTool
    if ($toolSignature.Status -ne 'Valid' -or
        $toolSignature.SignerCertificate.Subject -notmatch '(^|,\s*)O=Microsoft Corporation(,|$)') {
        throw '签名工具未通过 Microsoft 签名核验，请使用 Windows SDK 的 signtool.exe。'
    }
}
$pythonPath = if ($PythonExecutable) { [IO.Path]::GetFullPath($PythonExecutable) } else { Join-Path $projectRoot '.venv\Scripts\python.exe' }
if (-not (Test-Path -LiteralPath $pythonPath)) { throw '构建解释器不存在，请创建项目 .venv 或指定 -PythonExecutable。' }
$releaseVersion = (& $pythonPath -c "from gaussian_lab import __version__; print(__version__)").Trim()
if ($LASTEXITCODE -ne 0 -or $releaseVersion -notmatch '^\d+\.\d+\.\d+$') { throw '应用版本无效。' }
$releaseTag = 'v' + $releaseVersion
$cudaStage = Join-Path $projectRoot "build/$releaseTag/cuda_runtime"
if (-not (Test-Path -LiteralPath (Join-Path $cudaStage 'RUNTIME-MANIFEST.json'))) {
    & $pythonPath scripts/stage_cuda_runtime.py --source $CudaRuntime --target $cudaStage
    if ($LASTEXITCODE -ne 0) { throw '随包 CUDA 运行组件整理失败。' }
}
& $pythonPath -m PyInstaller --noconfirm --distpath "dist/$releaseTag" --workpath "build/$releaseTag" GaussianLab.spec
if ($LASTEXITCODE -ne 0) { throw '可执行程序构建失败。' }
$application = Join-Path $projectRoot "dist/$releaseTag/GaussianLab/GaussianLab.exe"
if ($signRequested) {
    # /sha1 仅用于在证书库中定位证书，文件和 RFC 3161 时间戳均使用 SHA-256。
    & $signTool sign /s My /sha1 $SigningThumbprint /fd SHA256 /tr $TimestampUrl /td SHA256 $application
    if ($LASTEXITCODE -ne 0) { throw '签名或时间戳操作失败，已停止打包。' }
    & $signTool verify /pa /all /tw $application
    if ($LASTEXITCODE -ne 0) { throw '签名验证失败或有警告，已停止打包。' }
    $signature = Get-AuthenticodeSignature -LiteralPath $application
    if ($signature.Status -ne 'Valid' -or $signature.SignatureType -ne 'Authenticode' -or
        $signature.SignerCertificate.Thumbprint -ne $SigningThumbprint -or -not $signature.TimeStamperCertificate) {
        throw '签名者、嵌入签名或时间戳核对失败，已停止打包。'
    }
    Write-Output 'GaussianLab.exe 的 Authenticode 签名和时间戳已验证。'
} else {
    Write-Output '本次未请求签名，GaussianLab.exe 将以未签名状态打包。'
}
Copy-Item -LiteralPath $cudaStage -Destination (Join-Path $projectRoot "dist/$releaseTag/GaussianLab/_internal/cuda_runtime") -Recurse -Force
if (-not $SourceCache) {
    $previousCache = Join-Path $projectRoot 'releases/v0.1.0/qt-sources'
    if (Test-Path -LiteralPath $previousCache) { $SourceCache = $previousCache }
}
if ($SourceCache) { & $pythonPath scripts/prepare_release.py --source-cache $SourceCache }
else { & $pythonPath scripts/prepare_release.py }
if ($LASTEXITCODE -ne 0) { throw '发行文件整理失败。' }
Write-Output "发行文件已生成于 releases/$releaseTag。"
