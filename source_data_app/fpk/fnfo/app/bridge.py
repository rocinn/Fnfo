#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ESP32 OLED 状态屏桥接（fnOS fpk 应用版，零第三方依赖）

与仓库根目录的 fnos_bridge.py 功能一致：
  - CPU / 内存 / 温度 / 运行时间 / 网速 全部直读 /proc、/sys，不依赖 fnOS API
  - 每 1 秒把一行 JSON 写到 USB 串口，ESP32 收到后刷新 OLED
  - 串口不存在 / 中途断开时自动等待重连，进程永不退出

与 fnos_bridge.py 的差异：
  - 串口用标准库 termios 实现（fpk 内无需 pip 安装 pyserial）
  - SERIAL_DEV / PUSH_INTERVAL / UI_TYPE / THEME 由 cmd/main 从应用配置（bridge.conf）注入；
    UI_TYPE 与 THEME 可在状态页切换，切换后回写 bridge.conf，重启后保留
  - 日志直接打印到 stdout，由 cmd/main 重定向到 var/bridge.log
  - 内嵌一个状态页 HTTP 服务（默认 8964 端口）：桌面图标点开即可看到
    串口打开状态、推送统计、最近发送内容和日志尾部，并可切换数据界面（uiType）

推送 JSON 中的 uiType 字段决定 ESP32 的数据显示界面：
default 经典三段式（缺省）/ card 分区卡片式；
字段缺失或非法时 ESP32 按 default 处理，旧固件直接忽略该字段。
"""

import glob
import json
import os
import re
import socket
import sys
import termios
import threading
import time
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

UI_TYPES = ("default", "card")

SERIAL        = os.environ.get("SERIAL_DEV", "/dev/ttyACM0")
PUSH_INTERVAL = float(os.environ.get("PUSH_INTERVAL", "1"))
STATUS_PORT   = int(os.environ.get("STATUS_PORT", "8964"))
VERSION       = os.environ.get("BRIDGE_VERSION", "dev")   # cmd/main 从 manifest 注入
CONF_FILE     = os.environ.get("BRIDGE_CONF", "")          # cmd/main 注入，状态页改 uiType / 主题后回写持久化
UI_TYPE       = os.environ.get("UI_TYPE", "default").strip().lower()   # ESP32 数据界面样式
if UI_TYPE not in UI_TYPES:
    UI_TYPE = "default"
THEME         = os.environ.get("THEME", "auto").strip().lower()        # 状态页主题外观
if THEME not in ("dark", "light", "auto"):
    THEME = "auto"
HOST_PROC     = "/proc"
HOST_SYS      = "/sys"

# ---------------------------------------------------------------- 运行状态（状态页用）
STATE = {
    "serial_dev": SERIAL,
    "serial_open": False,
    "serial_error": "",
    "started_at": time.time(),
    "tx_total": 0,
    "tx_last_time": None,
    "tx_last_line": "",
    "tx_ok": False,          # 最近一轮是否成功写串口
}
LOG_RING = deque(maxlen=200)
LOG_LOCK = threading.Lock()

# ---------------------------------------------------------------- 日志
def log(m):
    line = f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {m}"
    print(line, flush=True)
    with LOG_LOCK:
        LOG_RING.append(line)

# ---------------------------------------------------------------- 状态页
STATUS_PAGE = """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Fnfo</title>
<script>
(function () {
  var t = "__DEFAULT_THEME__";
  if (t !== "light" && t !== "dark") {
    t = (window.matchMedia && matchMedia("(prefers-color-scheme: light)").matches) ? "light" : "dark";
  }
  document.documentElement.dataset.theme = t;
})();
</script>
<style>
  :root {
    color-scheme: dark;
    --accent: #60cdff;
    --accent-deep: #0090c8;
    --on-accent: #02131d;
    --text-1: #ffffff;
    --text-2: rgba(255,255,255,.79);
    --text-3: rgba(255,255,255,.55);
    --text-4: rgba(255,255,255,.38);
    --card: rgba(255,255,255,.045);
    --card-hover: rgba(255,255,255,.075);
    --stroke: rgba(255,255,255,.085);
    --stroke-hi: rgba(255,255,255,.17);
    --reveal: rgba(255,255,255,.07);
    --item-hover: rgba(255,255,255,.07);
    --btn-bg: rgba(255,255,255,.055);
    --track: rgba(255,255,255,.08);
    --popup-bg: rgba(38,42,46,.88);
    --logs-bg: rgba(8,10,12,.55);
    --shadow: 0 1px 2px rgba(0,0,0,.3), 0 10px 30px rgba(0,0,0,.22);
    --popup-shadow: 0 8px 30px rgba(0,0,0,.5);
    --ok: #79db75;
    --warn: #ffd166;
    --err: #ff9aa2;
    --ok-bg: rgba(121,219,117,.13);
    --ok-line: rgba(121,219,117,.38);
    --warn-bg: rgba(255,209,102,.13);
    --warn-line: rgba(255,209,102,.38);
  }
  :root[data-theme="light"] {
    color-scheme: light;
    --accent: #0078d4;
    --accent-deep: #106ebe;
    --on-accent: #ffffff;
    --text-1: rgba(0,0,0,.9);
    --text-2: rgba(0,0,0,.73);
    --text-3: rgba(0,0,0,.55);
    --text-4: rgba(0,0,0,.38);
    --card: rgba(255,255,255,.6);
    --card-hover: rgba(255,255,255,.82);
    --stroke: rgba(0,0,0,.06);
    --stroke-hi: rgba(0,0,0,.13);
    --reveal: rgba(0,0,0,.05);
    --item-hover: rgba(0,0,0,.05);
    --btn-bg: rgba(255,255,255,.65);
    --track: rgba(0,0,0,.08);
    --popup-bg: rgba(255,255,255,.92);
    --logs-bg: rgba(255,255,255,.55);
    --shadow: 0 1px 2px rgba(0,0,0,.05), 0 10px 30px rgba(0,0,0,.08);
    --popup-shadow: 0 8px 30px rgba(0,0,0,.16);
    --ok: #0e7a0e;
    --warn: #9d6700;
    --err: #c42b1c;
    --ok-bg: rgba(14,122,14,.1);
    --ok-line: rgba(14,122,14,.32);
    --warn-bg: rgba(157,103,0,.1);
    --warn-line: rgba(157,103,0,.32);
  }
  * { box-sizing: border-box; }
  html, body { height: 100%; }
  body { margin: 0; height: 100vh; overflow: hidden; display: flex; flex-direction: column;
         font-family: "Segoe UI Variable Text", "Segoe UI Variable", "Segoe UI",
                      system-ui, -apple-system, "Microsoft YaHei", sans-serif;
         color: var(--text-1);
         background:
           radial-gradient(1100px 560px at 78% -12%, rgba(0,144,200,.16), transparent 60%),
           radial-gradient(900px 520px at 8% 112%, rgba(96,205,255,.09), transparent 62%),
           linear-gradient(180deg, #1a1d21 0%, #14171a 55%, #101214 100%);
         background-attachment: fixed; }
  :root[data-theme="light"] body {
         background:
           radial-gradient(1100px 560px at 78% -12%, rgba(0,120,212,.11), transparent 60%),
           radial-gradient(900px 520px at 8% 112%, rgba(0,150,200,.08), transparent 62%),
           linear-gradient(180deg, #f7f9fc 0%, #f0f3f7 55%, #e9edf2 100%); }
  header { padding: 26px 32px 12px; display: flex; align-items: center; gap: 16px;
           flex-wrap: wrap; }
  .title-wrap { margin-right: auto; }
  .subtitle { font-size: 13px; color: var(--text-3); margin-top: 3px; }
  .infobadge { display: inline-flex; align-items: center; gap: 8px; height: 30px;
               padding: 0 14px; border-radius: 999px; font-size: 12.5px; font-weight: 600;
               background: var(--card-hover); border: 1px solid var(--stroke);
               color: var(--text-2);
               backdrop-filter: blur(20px); -webkit-backdrop-filter: blur(20px); }
  .infobadge .dot { width: 8px; height: 8px; border-radius: 50%; background: var(--text-3); }
  .infobadge.ok   { color: var(--ok); background: var(--ok-bg); border-color: var(--ok-line); }
  .infobadge.ok   .dot { background: var(--ok); box-shadow: 0 0 8px rgba(121,219,117,.6); }
  .infobadge.wait { color: var(--warn); background: var(--warn-bg); border-color: var(--warn-line); }
  .infobadge.wait .dot { background: var(--warn); box-shadow: 0 0 8px rgba(255,209,102,.55);
                         animation: pulse 1.6s ease-in-out infinite; }
  @keyframes pulse { 50% { opacity: .45; } }
  main { padding: 10px 32px 26px; flex: 1; min-height: 0; overflow: hidden;
         display: flex; flex-direction: column; }
  main > .cards, main > .setcard, main > h2 { flex: 0 0 auto; }   /* 只有日志区可被压缩 */
  .cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
           gap: 16px; margin-bottom: 16px; }
  .card { position: relative; border-radius: 8px; padding: 16px 18px 14px;
          background: var(--card); border: 1px solid var(--stroke);
          backdrop-filter: blur(28px) saturate(140%); -webkit-backdrop-filter: blur(28px) saturate(140%);
          box-shadow: var(--shadow);
          transition: transform .18s ease, border-color .18s ease, background-color .18s ease; }
  .card::before { content: ""; position: absolute; inset: 0; border-radius: inherit;
                  pointer-events: none;
                  background: radial-gradient(240px 200px at var(--mx, 50%) var(--my, 50%),
                              var(--reveal), transparent 70%);
                  opacity: 0; transition: opacity .3s; }
  .card:hover { border-color: var(--stroke-hi); background: var(--card-hover);
                transform: translateY(-1px); }
  .card:hover::before { opacity: 1; }
  .card .k { font-size: 12px; color: var(--text-3); margin-bottom: 8px; letter-spacing: .4px; }
  .card .k-hint { margin-left: 8px; color: var(--text-4); letter-spacing: 0; }
  .card .v { font-family: "Segoe UI Variable Display", "Segoe UI Variable", "Segoe UI",
                           system-ui, "Microsoft YaHei", sans-serif;
             font-size: 20px; font-weight: 600; overflow-wrap: anywhere; }
  .card .v.ok   { color: var(--ok); }
  .card .v.wait { color: var(--warn); }
  .card .v.err  { color: var(--err); }
  .card .sub { font-size: 12px; color: var(--text-3); margin-top: 6px;
               word-break: break-all; line-height: 1.55; }
  .prog { height: 4px; border-radius: 999px; background: var(--track);
          margin-top: 12px; overflow: hidden; }
  .prog > i { display: block; height: 100%; border-radius: inherit; width: 0;
              background: linear-gradient(90deg, var(--accent-deep), var(--accent));
              transition: width .5s ease; }
  .prog.warn > i { background: linear-gradient(90deg, var(--warn), var(--warn)); }
  .btn { height: 34px; padding: 0 16px; border-radius: 4px; cursor: pointer; white-space: nowrap;
         border: 1px solid var(--stroke); background: var(--btn-bg); color: var(--text-1);
         font: inherit; font-size: 13.5px; font-weight: 600;
         backdrop-filter: blur(20px); -webkit-backdrop-filter: blur(20px);
         transition: background .15s, border-color .15s, transform .06s; }
  .btn:hover { background: var(--card-hover); border-color: var(--stroke-hi); }
  .btn:active { transform: scale(.97); }
  .btn:disabled { opacity: .45; cursor: default; transform: none; }
  /* ---------------- Fluent ComboBox ---------------- */
  .combo { position: relative; flex: 1; min-width: 0; }
  .combo-btn { display: flex; align-items: center; gap: 8px; width: 100%; height: 34px;
               padding: 0 10px 0 12px; border-radius: 4px; cursor: pointer; text-align: left;
               border: 1px solid var(--stroke-hi); border-bottom-color: var(--text-4);
               background: var(--btn-bg); color: var(--text-1);
               font: inherit; font-size: 14px;
               backdrop-filter: blur(20px); -webkit-backdrop-filter: blur(20px);
               transition: background .15s, border-color .15s; }
  .combo-btn:hover { background: var(--card-hover); border-bottom-color: var(--text-2); }
  .combo-btn:focus-visible { outline: none; border-color: var(--accent);
                             border-bottom-color: var(--accent); }
  .combo.open .combo-btn { border-color: var(--accent); border-bottom-color: var(--accent); }
  .combo-text { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis;
                white-space: nowrap; }
  .combo-chev { flex: none; width: 12px; height: 12px;
                background-color: var(--text-3);
                -webkit-mask: url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='12' height='12' viewBox='0 0 12 12'><path d='M2 4l4 4 4-4' fill='none' stroke='black' stroke-width='1.6' stroke-linecap='round' stroke-linejoin='round'/></svg>") center / contain no-repeat;
                mask: url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='12' height='12' viewBox='0 0 12 12'><path d='M2 4l4 4 4-4' fill='none' stroke='black' stroke-width='1.6' stroke-linecap='round' stroke-linejoin='round'/></svg>") center / contain no-repeat;
                transition: transform .15s ease; }
  .combo.open .combo-chev { transform: rotate(180deg); }
  .combo-popup { position: absolute; top: calc(100% + 6px); left: 0; right: 0; z-index: 30;
                 max-height: 240px; overflow-y: auto; padding: 4px; border-radius: 8px;
                 background: var(--popup-bg); border: 1px solid var(--stroke);
                 box-shadow: var(--popup-shadow);
                 backdrop-filter: blur(30px) saturate(160%); -webkit-backdrop-filter: blur(30px) saturate(160%);
                 opacity: 0; transform: translateY(-4px); pointer-events: none;
                 transition: opacity .12s ease, transform .12s ease; }
  .combo.open .combo-popup { opacity: 1; transform: none; pointer-events: auto; }
  .combo-item { display: flex; align-items: center; gap: 8px; padding: 8px 10px;
                border-radius: 5px; font-size: 13.5px; color: var(--text-1); cursor: pointer;
                overflow-wrap: anywhere; }
  .combo-item:hover { background: var(--item-hover); }
  .combo-item .check { flex: none; width: 14px; height: 14px; opacity: 0; color: var(--accent); }
  .combo-item[aria-selected="true"] .check { opacity: 1; }
  .combo-popup::-webkit-scrollbar { width: 8px; }
  .combo-popup::-webkit-scrollbar-thumb { background: var(--track); border-radius: 999px; }
  /* ---------------- Fluent SegmentedControl（主题切换） ---------------- */
  .seg { display: inline-flex; padding: 3px; border-radius: 999px; height: 34px;
         background: var(--btn-bg); border: 1px solid var(--stroke);
         backdrop-filter: blur(20px); -webkit-backdrop-filter: blur(20px); }
  .seg button { border: 0; background: transparent; color: var(--text-2); height: 26px;
                padding: 0 18px; border-radius: 999px; font: inherit; font-size: 13px;
                font-weight: 600; cursor: pointer; transition: background .15s, color .15s; }
  .seg button:hover { color: var(--text-1); }
  .seg button[aria-pressed="true"] { background: var(--accent); color: var(--on-accent); }
  .setrow { display: flex; gap: 20px; flex-wrap: wrap; margin-top: 12px; }
  .setitem { flex: 1 1 260px; min-width: 0; }
  .setitem-narrow { flex: 0 1 auto; }
  h2 { font-size: 13px; font-weight: 600; color: var(--text-3); margin: 20px 0 10px;
       letter-spacing: .5px; }
  h2::before { content: ""; display: inline-block; width: 3px; height: 12px; border-radius: 2px;
               background: var(--accent); margin-right: 8px; vertical-align: -1px; }
  pre, code { font-family: "Cascadia Code", "Cascadia Mono", Consolas, Menlo, monospace; }
  #logs { flex: 1; min-height: 0; overflow-y: auto; border-radius: 8px; padding: 12px 16px;
          background: var(--logs-bg); border: 1px solid var(--stroke);
          backdrop-filter: blur(28px); -webkit-backdrop-filter: blur(28px);
          font-size: 12px; line-height: 1.75; color: var(--text-2); white-space: pre-wrap; }
  #logs::-webkit-scrollbar { width: 10px; }
  #logs::-webkit-scrollbar-thumb { background: var(--track); border-radius: 999px;
                                   border: 2px solid transparent; background-clip: content-box; }
  #logs::-webkit-scrollbar-thumb:hover { background-color: var(--stroke-hi); }
  footer { text-align: center; color: var(--text-4); font-size: 12px; padding: 4px 0 22px; }
  footer b { color: var(--text-3); font-weight: 600; }
  #toast { position: fixed; left: 50%; bottom: 28px; z-index: 50;
           transform: translateX(-50%) translateY(16px);
           background: var(--popup-bg); border: 1px solid var(--stroke-hi); border-radius: 6px;
           padding: 10px 18px; font-size: 13px; color: var(--text-1);
           backdrop-filter: blur(30px); -webkit-backdrop-filter: blur(30px);
           box-shadow: var(--popup-shadow);
           opacity: 0; pointer-events: none;
           transition: opacity .25s ease, transform .25s ease; }
  #toast.show { opacity: 1; transform: translateX(-50%) translateY(0); }
  #toast.err { border-color: var(--err); color: var(--err); }
  @keyframes rise { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: none; } }
  header, .cards .card, .setcard, main > h2, #logs { animation: rise .45s cubic-bezier(.2,.8,.2,1) backwards; }
  .cards .card:nth-child(1) { animation-delay: .05s; }
  .cards .card:nth-child(2) { animation-delay: .12s; }
  .cards .card:nth-child(3) { animation-delay: .19s; }
  .cards .card:nth-child(4) { animation-delay: .26s; }
  .setcard { animation-delay: .32s; }
  main > h2 { animation-delay: .38s; }
  #logs { animation-delay: .44s; }
  /* ---------------- 移动端适配（窄屏手机直接访问状态页） ---------------- */
  @media (max-width: 640px) {
    body { height: auto; min-height: 100vh; overflow: auto; }   /* 整页滚动，不再挤压日志区 */
    header { padding: 16px 16px 8px; gap: 10px; }
    .subtitle { font-size: 12px; }
    .infobadge { height: 28px; padding: 0 12px; font-size: 12px; }
    main { padding: 6px 16px 14px; overflow: visible; }
    .cards { grid-template-columns: 1fr 1fr; gap: 10px; margin-bottom: 10px; }
    .card { padding: 12px 14px 10px; }
    .card .k { font-size: 11px; margin-bottom: 6px; }
    .card .v { font-size: 17px; }
    .card .sub { font-size: 11px; margin-top: 4px; }
    .setrow { gap: 12px; margin-top: 8px; }
    .setitem { flex: 1 1 100%; }                                 /* 设置项整行排列 */
    .setitem-narrow { flex: 1 1 100%; }
    .btn, .combo-btn { height: 40px; font-size: 14px; }          /* 触控目标加大 */
    .seg { height: 38px; }
    .seg button { height: 30px; padding: 0 16px; font-size: 13px; }
    .combo-popup { max-height: 50vh; }
    h2 { margin: 14px 0 8px; }
    #logs { flex: none; height: 42vh; min-height: 200px; }        /* 日志区固定高度内部滚动 */
    footer { padding: 2px 0 16px; font-size: 11px; }
    #toast { bottom: 18px; max-width: calc(100vw - 32px); text-align: center; }
  }
</style>
</head>
<body>
<header>
  <div class="title-wrap">
    <div class="subtitle">USB 串口数据推送 · 每秒刷新</div>
  </div>
  <span class="infobadge" id="badge"><span class="dot"></span><span id="badge_text">加载中…</span></span>
</header>
<main>
  <div class="cards">
    <div class="card"><div class="k">串口设备</div>
      <div class="v" id="c_serial">-</div><div class="sub" id="c_serial_sub"></div></div>
    <div class="card"><div class="k">串口状态</div>
      <div class="v" id="c_open">-</div><div class="sub" id="c_open_sub"></div></div>
    <div class="card"><div class="k">数据推送</div>
      <div class="v" id="c_tx">-</div><div class="sub" id="c_tx_sub"></div>
      <div class="prog" id="tx_prog_wrap"><i id="tx_prog"></i></div></div>
    <div class="card"><div class="k">进程已运行</div>
      <div class="v" id="c_up">-</div><div class="sub" id="c_up_sub"></div></div>
  </div>
  <div class="card setcard" style="margin-bottom:18px">
    <div class="k">设备设置<span class="k-hint">选择即生效并保存，重启后保留</span></div>
    <div class="setrow">
      <div class="setitem"><div class="k">串口设备</div>
        <div style="display:flex;gap:8px">
          <div class="combo" id="ser_sel" data-combo>
            <button type="button" class="combo-btn" aria-haspopup="listbox" aria-expanded="false">
              <span class="combo-text"></span><span class="combo-chev"></span></button>
            <div class="combo-popup" role="listbox"></div>
          </div>
          <button id="ser_refresh" class="btn" type="button" title="重新检测串口设备（如刚插入的设备）">刷新</button>
        </div></div>
      <div class="setitem"><div class="k">数据界面</div>
        <div class="combo" id="ui_sel" data-combo>
          <button type="button" class="combo-btn" aria-haspopup="listbox" aria-expanded="false">
            <span class="combo-text"></span><span class="combo-chev"></span></button>
          <div class="combo-popup" role="listbox">
            <div class="combo-item" role="option" data-value="default" aria-selected="false">
              <svg class="check" viewBox="0 0 16 16"><path d="M6.5 12.3 2.9 8.7l1.4-1.4 2.2 2.2 5.2-5.2 1.4 1.4z" fill="currentColor"/></svg>
              <span>经典布局（IP 大字居中）</span></div>
            <div class="combo-item" role="option" data-value="card" aria-selected="false">
              <svg class="check" viewBox="0 0 16 16"><path d="M6.5 12.3 2.9 8.7l1.4-1.4 2.2 2.2 5.2-5.2 1.4 1.4z" fill="currentColor"/></svg>
              <span>分区卡片布局</span></div>
          </div>
        </div></div>
      <div class="setitem setitem-narrow"><div class="k">主题外观</div>
        <div class="seg" role="group" aria-label="主题外观">
          <button type="button" data-theme-set="dark" aria-pressed="true">深色</button>
          <button type="button" data-theme-set="light" aria-pressed="false">浅色</button>
        </div></div>
    </div>
  </div>
  <h2>运行日志（最近 60 条，最新在最上；每 10 条记 1 条 TX 内容）</h2>
  <div id="logs">-</div>
</main>
<footer>v<b id="f_ver">-</b> · 推送周期 <b id="f_iv">1</b>s · 数据界面 <b id="f_ui">-</b> · 状态页端口 <b id="f_port">-</b></footer>
<div id="toast" role="status"></div>
<script>
function currentTheme() { return document.documentElement.dataset.theme === "light" ? "light" : "dark"; }
function applyTheme(t, save) {
  document.documentElement.dataset.theme = t;
  document.querySelectorAll("[data-theme-set]").forEach(function (b) {
    b.setAttribute("aria-pressed", String(b.dataset.themeSet === t));
  });
  if (save) {
    fetch("/api/theme", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ theme: t })
    }).then(r => r.json()).then(resp => {
      if (!resp.ok) toast("主题保存失败，请查看日志", true);
      else toast("主题已保存");
    }).catch(() => toast("主题保存失败：无法连接", true));
  }
}
document.querySelectorAll("[data-theme-set]").forEach(function (b) {
  b.addEventListener("click", function () { applyTheme(b.dataset.themeSet, true); });
});
applyTheme(currentTheme(), false);

/* ---------------- Fluent ComboBox ---------------- */
var CHECK_SVG = '<svg class="check" viewBox="0 0 16 16"><path d="M6.5 12.3 2.9 8.7l1.4-1.4 2.2 2.2 5.2-5.2 1.4 1.4z" fill="currentColor"/></svg>';
function comboClose(el) {
  el.classList.remove("open");
  el.querySelector(".combo-btn").setAttribute("aria-expanded", "false");
}
function comboOpen(el) {
  document.querySelectorAll(".combo.open").forEach(comboClose);
  el.classList.add("open");
  el.querySelector(".combo-btn").setAttribute("aria-expanded", "true");
}
function comboRender(el) {
  var popup = el.querySelector(".combo-popup");
  popup.innerHTML = el._options.map(function (o) {
    return '<div class="combo-item" role="option" data-value="' + esc(o.value) + '" aria-selected="'
         + String(o.value === el._value) + '">' + CHECK_SVG + "<span>" + esc(o.text) + "</span></div>";
  }).join("");
  var cur = el._options.filter(function (o) { return o.value === el._value; })[0];
  el.querySelector(".combo-text").textContent = cur ? cur.text : "-";
}
function comboSetOptions(el, options, value, silent) {
  el._options = options;
  if (value !== undefined && value !== null) el._value = value;
  if (!el._options.some(function (o) { return o.value === el._value; }) && el._options.length) {
    el._value = el._options[0].value;
    if (!silent) el.dispatchEvent(new CustomEvent("combo:change", { detail: { value: el._value } }));
  }
  comboRender(el);
}
function comboSetValue(el, value, silent) {
  if (el._value === value) return;
  el._value = value;
  comboRender(el);
}
function initCombo(el) {
  el._options = Array.prototype.map.call(el.querySelectorAll(".combo-item"), function (item) {
    return { value: item.dataset.value, text: item.querySelector("span").textContent };
  });
  el._value = "";
  el.querySelector(".combo-btn").addEventListener("click", function () {
    el.classList.contains("open") ? comboClose(el) : comboOpen(el);
  });
  el.querySelector(".combo-popup").addEventListener("click", function (e) {
    var item = e.target.closest(".combo-item");
    if (!item) return;
    comboSetValue(el, item.dataset.value);
    comboClose(el);
    el.dispatchEvent(new CustomEvent("combo:change", { detail: { value: item.dataset.value } }));
  });
  document.addEventListener("pointerdown", function (e) {
    if (!el.contains(e.target)) comboClose(el);
  });
  el.addEventListener("keydown", function (e) {
    if (e.key === "Escape") { comboClose(el); el.querySelector(".combo-btn").focus(); }
  });
}
document.querySelectorAll("[data-combo]").forEach(initCombo);

function fmtUp(s) {
  if (s < 60) return s + " 秒";
  if (s < 3600) return Math.floor(s/60) + " 分 " + (s%60) + " 秒";
  return Math.floor(s/86400) + " 天 " + Math.floor(s%86400/3600) + " 时 "
       + Math.floor(s%3600/60) + " 分";
}
function esc(t) {
  return (t || "").replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
}
var toastTimer;
function toast(msg, isErr) {
  var t = document.getElementById("toast");
  t.textContent = msg;
  t.className = isErr ? "err show" : "show";
  clearTimeout(toastTimer);
  toastTimer = setTimeout(function () { t.className = ""; }, 2600);
}
document.addEventListener("pointermove", function (e) {
  var c = e.target && e.target.closest && e.target.closest(".card");
  if (!c) return;
  var r = c.getBoundingClientRect();
  c.style.setProperty("--mx", (e.clientX - r.left) + "px");
  c.style.setProperty("--my", (e.clientY - r.top) + "px");
});
function refresh(force) {
  return fetch("/api/status").then(r => r.json()).then(s => {
    const badge = document.getElementById("badge");
    const badgeText = document.getElementById("badge_text");
    if (s.serial_open) { badgeText.textContent = "运行中 · 正在推送"; badge.className = "infobadge ok"; }
    else { badgeText.textContent = "运行中 · 等待串口"; badge.className = "infobadge wait"; }

    document.getElementById("c_serial").textContent = s.serial_dev;
    document.getElementById("c_serial_sub").textContent =
        "发送周期 " + s.push_interval + "s";

    const open = document.getElementById("c_open");
    if (s.serial_open) { open.textContent = "已打开"; open.className = "v ok"; }
    else { open.textContent = "等待设备"; open.className = "v wait"; }
    document.getElementById("c_open_sub").textContent =
        s.serial_error ? "错误：" + s.serial_error : "串口不可用时自动重连";

    const tx = document.getElementById("c_tx");
    const prog = document.getElementById("tx_prog");
    const progWrap = document.getElementById("tx_prog_wrap");
    if (s.tx_last_time) {
      const age = Math.max(0, Math.round(s.now - s.tx_last_time));
      tx.textContent = "累计 " + s.tx_total + " 行";
      tx.className = age <= 5 ? "v ok" : "v wait";
      document.getElementById("c_tx_sub").textContent = "最近发送：" + age + " 秒前";
      const pct = Math.max(0, 100 - age / Math.max(0.5, s.push_interval) * 100);
      prog.style.width = Math.min(100, pct) + "%";
      progWrap.classList.toggle("warn", age > s.push_interval * 2);
    } else {
      tx.textContent = "尚未发送"; tx.className = "v wait";
      document.getElementById("c_tx_sub").textContent = "";
      prog.style.width = "0%";
      progWrap.classList.remove("warn");
    }

    document.getElementById("c_up").textContent = fmtUp(s.process_uptime);
    document.getElementById("c_up_sub").textContent =
        new Date(s.started_at * 1000).toLocaleString();

    document.getElementById("logs").textContent =
        (s.logs || []).slice().reverse().join("\\n") || "（暂无）";
    document.getElementById("f_ver").textContent = s.version;
    document.getElementById("f_iv").textContent = s.push_interval;
    document.getElementById("f_ui").textContent = s.ui_type;
    document.getElementById("f_port").textContent = s.status_port;
    if (s.theme === "dark" || s.theme === "light") applyTheme(s.theme, false);
    const sel = document.getElementById("ui_sel");
    if (sel && !sel.matches(":focus-within")) comboSetValue(sel, s.ui_type);
    const serSel = document.getElementById("ser_sel");
    if (serSel && (force || !serSel.matches(":focus-within"))) {
      const ports = (s.serial_ports || []).slice();
      if (ports.indexOf(s.serial_dev) < 0) ports.unshift(s.serial_dev);
      comboSetOptions(serSel, ports.map(p => ({ value: p, text: p })), s.serial_dev);
    }
  }).catch(() => {
    const badge = document.getElementById("badge");
    document.getElementById("badge_text").textContent = "无法获取状态";
    badge.className = "infobadge";
  });
}
refresh();
setInterval(refresh, 2000);
document.getElementById("ui_sel").addEventListener("combo:change", function (e) {
  fetch("/api/ui_type", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ui_type: e.detail.value })
  }).then(r => r.json()).then(resp => {
    if (!resp.ok) toast("设置失败，请查看日志", true);
    else toast("数据界面已切换并保存");
    refresh();
  }).catch(() => { toast("设置失败：无法连接", true); });
});
document.getElementById("ser_sel").addEventListener("combo:change", function (e) {
  fetch("/api/serial_dev", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ serial_dev: e.detail.value })
  }).then(r => r.json()).then(resp => {
    if (!resp.ok) toast("串口设置失败，请查看日志", true);
    else toast("串口已切换，正在重新打开…");
    refresh();
  }).catch(() => { toast("设置失败：无法连接", true); });
});
document.getElementById("ser_refresh").onclick = function () {
  const btn = this;
  btn.disabled = true;
  refresh(true).finally(() => { btn.disabled = false; });
};
</script>
</body>
</html>
"""

def detect_ports():
    """列出串口设备：/dev/ttyACM*、/dev/ttyUSB*，以及不与二者重复的 /dev/serial/by-id/*。
    by-id 下的符号链接通常指向同一个 tty 设备（如 ESP32 的 USB JTAG/Serial 调试单元
    会同时枚举出 /dev/ttyACM0 和一条很长的 by-id 路径），同设备时只保留短路径。"""
    ports = sorted(set(glob.glob("/dev/ttyACM*") + glob.glob("/dev/ttyUSB*")))
    covered = {os.path.realpath(p) for p in ports}
    for p in sorted(glob.glob("/dev/serial/by-id/*")):
        if os.path.realpath(p) not in covered:
            ports.append(p)
    return ports

def snapshot():
    with LOG_LOCK:
        logs = list(LOG_RING)
    now = time.time()
    return {
        "serial_dev": STATE["serial_dev"],
        "serial_open": STATE["serial_open"],
        "serial_error": STATE["serial_error"],
        "tx_total": STATE["tx_total"],
        "tx_last_time": STATE["tx_last_time"],
        "tx_last_line": STATE["tx_last_line"],
        "started_at": STATE["started_at"],
        "process_uptime": int(now - STATE["started_at"]),
        "version": VERSION,
        "push_interval": PUSH_INTERVAL,
        "status_port": STATUS_PORT,
        "ui_type": UI_TYPE,
        "theme": THEME,
        "serial_ports": detect_ports(),
        "now": now,
        "logs": logs[-60:],
    }

class StatusHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path in ("/", "/index.html"):
            page = STATUS_PAGE.replace("__DEFAULT_THEME__",
                                       THEME if THEME in ("dark", "light") else "auto")
            body = page.encode("utf-8")
            ctype = "text/html; charset=utf-8"
        elif self.path == "/api/status":
            body = json.dumps(snapshot(), ensure_ascii=False).encode("utf-8")
            ctype = "application/json; charset=utf-8"
        else:
            self.send_response(404)
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        if self.path == "/api/ui_type":
            key, val = "ui_type", "ui_type"
        elif self.path == "/api/serial_dev":
            key, val = "serial_dev", "serial_dev"
        elif self.path == "/api/theme":
            key, val = "theme", "theme"
        else:
            self.send_response(404)
            self.end_headers()
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(length) or b"{}")
        except (ValueError, TypeError, json.JSONDecodeError):
            body = {}
        if not isinstance(body, dict):
            body = {}
        if key == "ui_type":
            ok = set_ui_type(body.get(val, ""))
        elif key == "theme":
            ok = set_theme(body.get(val, ""))
        else:
            ok = set_serial_dev(body.get(val, ""))
        payload = json.dumps({"ok": ok, key: body.get(val, "")}).encode("utf-8")
        self.send_response(200 if ok else 400)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, fmt, *args):
        pass               # 访问日志不进 bridge.log

def _rewrite_conf(key, value):
    """回写 bridge.conf 中某个 KEY= 行（不存在则追加）；失败仅记日志，不影响本次切换。"""
    if not CONF_FILE:
        return
    try:
        lines = []
        replaced = False
        if os.path.exists(CONF_FILE):
            with open(CONF_FILE, encoding="utf-8") as f:
                for line in f:
                    if line.startswith(key + "="):
                        lines.append(f"{key}={value}\n")
                        replaced = True
                    else:
                        lines.append(line)
        if not replaced:
            lines.append(f"{key}={value}\n")
        tmp = CONF_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.writelines(lines)
        os.replace(tmp, CONF_FILE)
    except OSError as e:
        log(f"回写 {key} 到 {CONF_FILE} 失败（不影响本次切换）: {e}")


def set_ui_type(t):
    """状态页切换数据界面：立即生效，并回写 bridge.conf 使重启后保留。"""
    global UI_TYPE
    t = (t or "").strip().lower()
    if t not in UI_TYPES:
        return False
    UI_TYPE = t
    _rewrite_conf("UI_TYPE", t)
    log(f"数据界面已切换为: {t}")
    return True


def set_theme(t):
    """状态页切换主题外观：立即生效，并回写 bridge.conf 使重启后保留。"""
    global THEME
    t = (t or "").strip().lower()
    if t not in ("dark", "light", "auto"):
        return False
    THEME = t
    _rewrite_conf("THEME", t)
    log(f"主题外观已切换为: {t}")
    return True


# 状态页请求切换串口时置位，由主循环安全地关闭旧 fd 并按新设备重开
REOPEN = {"requested": False}


def set_serial_dev(dev):
    """状态页切换串口设备：校验 /dev/ 路径，回写配置，并请求主循环重开串口。"""
    global SERIAL
    dev = (dev or "").strip()
    if not re.fullmatch(r"/dev/[A-Za-z0-9_./+-]+", dev):
        return False
    if dev == SERIAL:
        return True
    SERIAL = dev
    STATE["serial_dev"] = dev
    _rewrite_conf("SERIAL_DEV", dev)
    REOPEN["requested"] = True
    log(f"串口设备已切换为: {dev}，正在重新打开...")
    return True


def start_status_server():
    try:
        srv = ThreadingHTTPServer(("0.0.0.0", STATUS_PORT), StatusHandler)
    except OSError as e:
        log(f"状态页启动失败（端口 {STATUS_PORT} 被占用？{e}），串口推送不受影响")
        return
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    log(f"状态页已启动: http://<NAS-IP>:{STATUS_PORT}/")

# ---------------------------------------------------------------- 基础读取
def read_proc(path):
    with open(os.path.join(HOST_PROC, path)) as f:
        return f.read()

def lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.connect(("8.8.8.8", 80))
    ip = s.getsockname()[0]
    s.close()
    return ip

# ---------------------------------------------------------------- 串口：循环等待，绝不退出
def open_serial():
    """打开串口并配置为 115200 原始模式，失败则每 2 秒重试（设备未插/权限问题都不退出）。"""
    while True:
        try:
            fd = os.open(SERIAL, os.O_RDWR | getattr(os, "O_NOCTTY", 0)
                         | getattr(os, "O_NONBLOCK", 0))
            try:
                attrs = termios.tcgetattr(fd)
                attrs[0] &= ~(termios.IGNBRK | termios.BRKINT | termios.PARMRK
                              | termios.ISTRIP | termios.INLCR | termios.IGNCR
                              | termios.ICRNL | termios.IXON)
                attrs[1] &= ~termios.OPOST
                attrs[2] &= ~(termios.CSIZE | termios.PARENB)
                attrs[2] |= termios.CS8 | termios.CLOCAL | termios.CREAD
                attrs[3] &= ~(termios.ECHO | termios.ECHONL | termios.ICANON
                              | termios.ISIG | termios.IEXTEN)
                attrs[4] = termios.B115200
                attrs[5] = termios.B115200
                termios.tcsetattr(fd, termios.TCSANOW, attrs)
            except termios.error:
                pass          # 个别驱动不支持完整 termios 属性，USB CDC 下不影响写入
            STATE["serial_open"] = True
            STATE["serial_error"] = ""
            log(f"串口已打开: {SERIAL}")
            return fd
        except OSError as e:
            STATE["serial_open"] = False
            STATE["serial_error"] = str(e)
            log(f"串口 {SERIAL} 暂不可用（{e}），2秒后重试...")
            time.sleep(2)

# ---------------------------------------------------------------- 数据采集
_prev_cpu = None
def cpu_usage():
    """/proc/stat 两次采样求差，计算 CPU 使用率（idle+iowait 视为空闲）"""
    global _prev_cpu
    cur = list(map(int, read_proc("stat").splitlines()[0].split()[1:]))
    if _prev_cpu is None:
        _prev_cpu = cur
        return 0.0
    d = [c - p for c, p in zip(cur, _prev_cpu)]
    _prev_cpu = cur
    total = sum(d)
    idle = d[3] + d[4]
    return round((1 - idle / total) * 100, 1) if total else 0.0

def cpu_temp():
    """取所有 thermal_zone 中的最高温度（摄氏度），无则返回 None"""
    temps = []
    zdir = os.path.join(HOST_SYS, "class/thermal")
    try:
        for z in os.listdir(zdir):
            if z.startswith("thermal_zone"):
                t = open(os.path.join(zdir, z, "temp")).read().strip()
                if t.isdigit():
                    temps.append(int(t) / 1000)
    except (FileNotFoundError, PermissionError):
        pass
    return round(max(temps)) if temps else None

def mem_pct():
    """(总量-可用)/总量，/proc/meminfo 内核直接给出的数字"""
    info = {}
    for line in read_proc("meminfo").splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            info[k.strip()] = int(v.strip().split()[0])   # 单位 kB
    total = info.get("MemTotal", 0)
    avail = info.get("MemAvailable", 0)
    return round((total - avail) / total * 100, 1) if total else 0

def uptime_s():
    return int(float(read_proc("uptime").split()[0]))

_prev_net = {}
def net_speeds():
    """/proc/net/dev 相邻两次采样差值，汇总所有网卡（排除 lo）"""
    global _prev_net
    rx_sum = tx_sum = 0
    now = time.time()
    for line in read_proc("net/dev").splitlines()[2:]:
        if ":" not in line:
            continue
        name, data = line.split(":", 1)
        name = name.strip()
        if name == "lo":
            continue
        f = data.split()
        rx, tx = int(f[0]), int(f[8])
        prev = _prev_net.get(name)
        if prev:
            dt = now - prev["t"]
            if dt > 0:
                rx_sum += max(0, int((rx - prev["rx"]) / dt))
                tx_sum += max(0, int((tx - prev["tx"]) / dt))
        _prev_net[name] = {"rx": rx, "tx": tx, "t": now}
    return rx_sum, tx_sum

# ---------------------------------------------------------------- 主循环
def main():
    log(f"Fnfo 推送服务已启动 (fpk)  串口={SERIAL}  周期={PUSH_INTERVAL}s  主题={THEME}")
    start_status_server()
    fd = open_serial()
    round_no = 0
    while True:
        if REOPEN["requested"]:             # 状态页切换了串口设备：关旧 fd，按新设备重开
            REOPEN["requested"] = False
            log(f"按状态页请求切换到串口 {SERIAL}")
            try:
                os.close(fd)
            except OSError:
                pass
            STATE["serial_open"] = False
            fd = open_serial()
        round_no += 1
        try:
            rx, tx = net_speeds()
            d = dict(
                ip=lan_ip(), port=5666,
                cpu=cpu_usage(), mem=mem_pct(),
                cputemp=cpu_temp(), uptime=uptime_s(),
                rx=rx, tx=tx, ts=int(time.time()), online=True,
                uiType=UI_TYPE,
            )
            line = (json.dumps(d, separators=(",", ":")) + "\n").encode()
            try:
                os.write(fd, line)
                STATE["tx_total"] += 1
                STATE["tx_last_time"] = time.time()
                STATE["tx_last_line"] = line.decode(errors="replace").strip()
                STATE["tx_ok"] = True
            except BlockingIOError:
                pass          # 设备暂时写不进（缓冲满），本轮丢弃，下个周期重试
            if round_no % 10 == 1:          # 每10条记一次日志，避免日志膨胀
                log(f"TX -> {STATE['tx_last_line']}")
        except OSError as e:                # 串口被拔 / 写入失败：关闭重开
            STATE["tx_ok"] = False
            log(f"串口写入失败（{e}），重新打开串口...")
            try:
                os.close(fd)
            except OSError:
                pass
            fd = open_serial()
        except Exception as e:
            log(f"出错: {type(e).__name__}: {e}")
        time.sleep(PUSH_INTERVAL)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        log("收到中断，退出")
        sys.exit(0)
