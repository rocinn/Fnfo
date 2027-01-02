import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from '@/components/ui/accordion'
import { useReveal } from '@/hooks/useReveal'

const FAQS = [
  {
    q: 'ESP32-C3 Super Mini 和 Pro Mini 的外壳能通用吗？',
    a: '上盖、前面板、螺丝和固件都能通用；底板板坑不通用（Super Mini 板坑 18.4×22.6 mm，Pro Mini 板身长 24 mm 需 18.4×24.0 mm 板坑）。Pro Mini 只需到「下载与部署」区点「Pro Mini 专用底板单独下载（小 zip）」，搭配 A~F 任意外观的上盖和前面板即可；也可在外壳展示区顶部切换主板查看 3D 底板效果。',
  },
  {
    q: '怎么调小屏背光亮度？',
    a: '先拔掉 USB 断电，把屏幕 BLK 从 3V3 改接到开发板丝印 3（GPIO3：Type-C 口朝上俯视时左侧第 5 针，在 3.3 往下隔一针、DC 脚正下方），再插回 USB。在状态页「屏幕背光」用开关控制背光通断、拖动滑块调亮度，背光自动跟随当前推送通道（USB 串口或蓝牙 BLE，蓝牙背光需应用 2.4.13+ 与固件 2.3.18+）。5% 附近轻微闪烁属低电流下正常现象，日常 20%–100% 最稳。',
  },
  {
    q: 'BLK 接 3V3 时为什么滑块调不了亮度？',
    a: 'BLK 接在 3.3V 电源脚时背光 LED 由电源直供，软件无法切断或限制这路电流，ST7735 本身也没有背光亮度寄存器。此时开关按钮只能控制面板画面熄/亮（暗处仍有背光微光）。要真正调亮度或断电熄灭，请把 BLK 挪到 GPIO3；若保留 3V3 接线，把固件宏 TFT_BL_PIN 改为 -1 重烧即可。',
  },
  {
    q: '背光亮但无内容？',
    a: '检查 SCL / SDA / RES / DC / CS 五根信号线是否插错位、杜邦线是否接触不良。',
  },
  {
    q: '画面整体偏移、卷边？',
    a: '不同批次屏幕常见偏移 0 / 1 / 24 / 26，调整 sketch 顶部的 TFT_COL_OFFSET / TFT_ROW_OFFSET。',
  },
  {
    q: '颜色不对或上下颠倒？',
    a: '红蓝对调把 sketch 顶部 TFT_BGR 改 false；上下颠倒把旋转参数 3 改 1。',
  },
  {
    q: '花屏、雪花点？',
    a: '把 sketch 里 SPI 频率从 40000000 降到 20000000，并尽量缩短 SPI 杜邦线。',
  },
  {
    q: 'NAS 上找不到 ttyUSB0？',
    a: 'ESP32-C3 是原生 USB，枚举为 /dev/ttyACM0（用 ls /dev/ttyACM* 查看），不是 ttyUSB0。多台串口设备时建议在服务里改用 /dev/serial/by-id/xxx 防止串口名漂移。',
  },
  {
    q: 'IDE 串口监视器打不开端口？',
    a: '串口与 NAS 桥互斥：调试时先 systemctl stop fnos-bridge，完事再 start。',
  },
  {
    q: '重启 NAS 后屏幕不显示？',
    a: '确认 systemd 服务已 enable；脚本会在 ESP32 上电后自动续上连接。',
  },
  {
    q: '蓝牙通道连不上？',
    a: 'fnOS 应用状态页提供「检测蓝牙环境」与「一键修复」（自动安装 bluez、解锁 rfkill、D-Bus 上电）。仍不行时按状态页结论处理：无硬件换 USB 蓝牙适配器，有硬件缺驱动查 dmesg 蓝牙日志。广播名为 FNFO_ + MAC 末 4 位。',
  },
  {
    q: '从 2.0 升级后 Wi-Fi 通道没了？',
    a: '2.1 起移除全部 Wi-Fi 逻辑（配网 / HTTP API），无线请使用蓝牙 BLE 通道；旧 bridge.conf 的 WIFI_* 键升级时自动清理。',
  },
]

export default function Faq() {
  const ref = useReveal<HTMLDivElement>()

  return (
    <section id="faq" className="scroll-mt-14">
      <div ref={ref} className="reveal mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:py-12">
        <h2 className="font-display text-2xl font-semibold tracking-tight sm:text-3xl">常见问题</h2>
        <p className="mt-3 max-w-2xl text-sm leading-relaxed text-muted-foreground sm:text-base">
          烧录、接线、排障的完整说明在仓库 README，这里收录最高频的几条。
        </p>

        <Accordion type="single" collapsible className="mt-8 rounded-xl border border-border bg-card shadow-fluent-card">
          {FAQS.map((f, i) => (
            <AccordionItem key={f.q} value={`item-${i}`} className="px-5 last:border-b-0">
              <AccordionTrigger className="cursor-pointer py-4 text-left text-sm font-medium hover:no-underline">
                {f.q}
              </AccordionTrigger>
              <AccordionContent className="pb-4 text-sm leading-relaxed text-muted-foreground">
                {f.a}
              </AccordionContent>
            </AccordionItem>
          ))}
        </Accordion>
      </div>
    </section>
  )
}
