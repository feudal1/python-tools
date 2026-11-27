# popup.ps1 — 耳机连接提示窗：连接时弹出，音量到目标值自动隐藏
# 由 bt_volume_fix.ps1 在检测到端点激活时拉起：
#   powershell -NoProfile -STA -ExecutionPolicy Bypass -File popup.ps1 -EndpointId <id>
# 自己轮询端点音量，到 6 自关；超时/多次读失败也自关，不依赖父进程回收

param(
    [Parameter(Mandatory=$true)][string]$EndpointId,
    [double]$Target = 0.06,
    [int]$TimeoutSec = 40
)

$ErrorActionPreference = 'Continue'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing

# Core Audio COM 互操作（与 bt_volume_fix.ps1 相同）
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
    }
}
'@
Add-Type -TypeDefinition $src -Language CSharp

function Get-Vol {
    try { [CoreAudioHelper.Audio]::GetVol($EndpointId) } catch { -1 }
}

# 右下角小置顶窗（任务栏上方）
$form = New-Object System.Windows.Forms.Form
$form.FormBorderStyle = 'None'
$form.TopMost = $true
$form.ShowInTaskbar = $false
$form.StartPosition = 'Manual'
$form.Size = New-Object System.Drawing.Size(300, 80)
$wa = [System.Windows.Forms.Screen]::PrimaryScreen.WorkingArea
$form.Location = New-Object System.Drawing.Point(($wa.Right - 316), ($wa.Bottom - 150))
$form.BackColor = [System.Drawing.Color]::FromArgb(24, 24, 28)

$label = New-Object System.Windows.Forms.Label
$label.Dock = 'Fill'
$label.ForeColor = [System.Drawing.Color]::White
$label.Font = New-Object System.Drawing.Font('Microsoft YaHei UI', 12)
$label.TextAlign = 'MiddleCenter'
$label.Text = '耳机已连接，音量调整中…'
$form.Controls.Add($label)

$script:deadline = (Get-Date).AddSeconds($TimeoutSec)
$script:fail = 0

$timer = New-Object System.Windows.Forms.Timer
$timer.Interval = 300
$timer.add_Tick({
    if ((Get-Date) -gt $script:deadline -or $script:fail -gt 20) { $form.Close(); return }
    $v = Get-Vol
    if ($v -lt 0) { $script:fail++; return }
    $script:fail = 0
    $label.Text = '耳机音量 {0}% → {1}%' -f [int]($v * 100 + 0.5), [int]($Target * 100)
    if ([Math]::Abs($v - $Target) -le 0.005) { $form.Close() }
})
$timer.Start()
[void]$form.ShowDialog()
$timer.Dispose()
$form.Dispose()
