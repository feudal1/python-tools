# bt_volume_fix.ps1 — 蓝牙耳机连接后自动把音量压回目标值
#
# 背景：EM037 耳机每次连接都会通过 AVRCP 绝对音量把系统音量推到 50%，
#       Windows 注册表（MMDevices/AVRCP）不保存该值，改记忆值无效，
#       只能在检测到耳机端点激活后用 Core Audio API 强制设回。
#
# 行为：端点从非激活变为激活（连接）后 2.5 秒设音量为 6，
#       之后 25 秒内若被耳机推高会压回；25 秒后完全不再干预手动调节。
#       脚本启动时若耳机已连着，也会执行一次同样的流程。
#
# 安装/卸载：见同目录 install.ps1 / README.md
# 日志：%LOCALAPPDATA%\bt_volume_fix\log.txt

$ErrorActionPreference = 'Continue'

# ---------- 配置 ----------
# EM037 音乐端点（MMDevices\Audio\Render 下的 GUID）；如需管其他耳机/通话端点，往数组里加
$endpointGuids = @(
    '{b3f2d3c2-4554-4093-aa1a-15f4a9a4a5da}'
)
$targetVolume = 0.06      # 6/100
$initialDelayMs = 2500    # 连接后等多久才设（等耳机先把 50 推上来）
$guardSeconds = 25        # 守护窗口时长
$pollMs = 1500            # 平时轮询端点状态的间隔
# --------------------------

$logDir = Join-Path $env:LOCALAPPDATA 'bt_volume_fix'
$logFile = Join-Path $logDir 'log.txt'

function Write-Log([string]$msg) {
    try {
        if (-not (Test-Path $logDir)) { New-Item -ItemType Directory -Path $logDir -Force | Out-Null }
        if ((Test-Path $logFile) -and ((Get-Item $logFile).Length -gt 200KB)) {
            Remove-Item $logFile -Force
        }
        Add-Content -Path $logFile -Value ('{0} {1}' -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $msg)
    } catch { }
}

# Core Audio COM 互操作（IMMDeviceEnumerator + IAudioEndpointVolume）
$src = @'
using System;
using System.Runtime.InteropServices;
namespace CoreAudioHelper {
    public class Audio {
        [ComImport, Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")]
        class MMDeviceEnumeratorComObject { }
        [Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
        interface IMMDeviceEnumerator {
            int EnumAudioEndpoints(int dataFlow, int dwMask, out int ppDevices);
            [PreserveSig] int GetDefaultAudioEndpoint(int dataFlow, int role, out IMMDevice ppDevice);
            [PreserveSig] int GetDevice([MarshalAs(UnmanagedType.LPWStr)] string pwstrId, out IMMDevice ppDevice);
        }
        [Guid("D666063F-1587-4E43-81F1-B948E807363F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
        interface IMMDevice {
            [PreserveSig] int Activate(ref Guid iid, int dwClsCtx, IntPtr pActivationParams, [MarshalAs(UnmanagedType.IUnknown)] out object ppInterface);
            [PreserveSig] int GetId([MarshalAs(UnmanagedType.LPWStr)] out string ppstrId);
        }
        [Guid("5CDF2C82-841E-4546-9722-0CF74078229A"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
        interface IAudioEndpointVolume {
            int RegisterControlChangeNotify(IntPtr pNotify);
            int UnregisterControlChangeNotify(IntPtr pNotify);
            int GetChannelCount(out int pnChannelCount);
            int SetMasterVolumeLevel(float fLevelDB, Guid ctx);
            [PreserveSig] int SetMasterVolumeLevelScalar(float fLevel, Guid ctx);
            int GetMasterVolumeLevel(out float pfLevelDB);
            [PreserveSig] int GetMasterVolumeLevelScalar(out float pfLevel);
        }
        static IAudioEndpointVolume GetVolume(IMMDevice dev) {
            Guid iid = new Guid("5CDF2C82-841E-4546-9722-0CF74078229A");
            object o; dev.Activate(ref iid, 23, IntPtr.Zero, out o); return (IAudioEndpointVolume)o;
        }
        public static float GetVol(string endpointId) {
            IMMDeviceEnumerator en = (IMMDeviceEnumerator)new MMDeviceEnumeratorComObject();
            IMMDevice dev; en.GetDevice(endpointId, out dev);
            var v = GetVolume(dev); float f; v.GetMasterVolumeLevelScalar(out f); return f;
        }
        public static void SetVol(string endpointId, float level) {
            IMMDeviceEnumerator en = (IMMDeviceEnumerator)new MMDeviceEnumeratorComObject();
            IMMDevice dev; en.GetDevice(endpointId, out dev);
            var v = GetVolume(dev); v.SetMasterVolumeLevelScalar(level, Guid.Empty);
        }
    }
}
'@
Add-Type -TypeDefinition $src -Language CSharp

function Get-EndpointState([string]$guid) {
    (Get-ItemProperty ("HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\MMDevices\Audio\Render\" + $guid) -Name DeviceState -ErrorAction SilentlyContinue).DeviceState
}

# 连接后的守护流程：先等耳机把 50 推上来，再设回 6，守护期内被推高就压回
function Invoke-Enforce([string]$guid) {
    $id = '{0.0.0.00000000}.' + $guid
    Write-Log ('connected, enforce in {0}ms' -f $initialDelayMs)
    Start-Sleep -Milliseconds $initialDelayMs
    $deadline = (Get-Date).AddSeconds($guardSeconds)
    while ((Get-Date) -lt $deadline) {
        if ((Get-EndpointState $guid) -ne 1) { Write-Log 'endpoint gone, stop guard'; return }
        try {
            $v = [CoreAudioHelper.Audio]::GetVol($id)
            if ([Math]::Abs($v - $targetVolume) -gt 0.02) {
                [CoreAudioHelper.Audio]::SetVol($id, $targetVolume)
                Write-Log ('volume {0:P0} pushed back to {1:P0}' -f $v, $targetVolume)
            }
        } catch {
            Write-Log ('get/set failed: ' + $_.Exception.Message)
            return
        }
        Start-Sleep -Milliseconds 1200
    }
    Write-Log 'guard window over'
}

# 单实例：已有副本在跑就退出
$mutex = New-Object System.Threading.Mutex($false, 'Global\bt_volume_fix_em037')
if (-not $mutex.WaitOne(0)) { exit }

Write-Log 'watcher started'

$prev = @{}
foreach ($g in $endpointGuids) { $prev[$g] = Get-EndpointState $g }

# 启动时耳机已连着（如开机前就连上），也执行一次
foreach ($g in $endpointGuids) {
    if ($prev[$g] -eq 1) { Invoke-Enforce $g }
}

while ($true) {
    Start-Sleep -Milliseconds $pollMs
    foreach ($g in $endpointGuids) {
        $s = Get-EndpointState $g
        if ($s -eq 1 -and $prev[$g] -ne 1) { Invoke-Enforce $g }
        $prev[$g] = $s
    }
}

