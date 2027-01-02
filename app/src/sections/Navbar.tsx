import { useEffect, useState } from 'react'
import { Download, Github, Menu, Usb, X } from 'lucide-react'
import { Link } from 'react-router'
import { RELEASES_URL, REPO_URL } from '@/config'

const NAV_ITEMS = [
  { href: '#ergo', label: 'Ergo 外壳' },
  { href: '#showcase', label: '经典外壳' },
  { href: '#features', label: '特性' },
  { href: '#protocol', label: '协议' },
  { href: '#download', label: '下载' },
  { href: '#faq', label: '常见问题' },
]

export default function Navbar() {
  const [scrolled, setScrolled] = useState(false)
  const [open, setOpen] = useState(false)

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 8)
    onScroll()
    window.addEventListener('scroll', onScroll, { passive: true })
    return () => window.removeEventListener('scroll', onScroll)
  }, [])

  return (
    <header
      className={`fixed inset-x-0 top-0 z-40 transition-[background-color,border-color] duration-200 ${
        scrolled ? 'acrylic border-b border-border' : 'border-b border-transparent bg-transparent'
      }`}
    >
      <nav className="mx-auto flex h-14 max-w-6xl items-center gap-4 px-4 sm:px-6" aria-label="主导航">
        <a
          href="#top"
          className="flex items-center gap-2.5 rounded-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          <img src="/images/icon.png" alt="" className="h-7 w-7 rounded-md" />
          <span className="font-display text-base font-semibold tracking-tight">Fnfo</span>
        </a>

        <div className="ml-auto hidden items-center gap-1 lg:flex">
          {NAV_ITEMS.map((item) => (
            <a
              key={item.href}
              href={item.href}
              className="rounded-md px-3 py-1.5 text-sm text-foreground/80 transition-colors hover:bg-secondary hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              {item.label}
            </a>
          ))}
          <Link
            to="/#flash"
            className="ml-2 inline-flex h-8 items-center gap-1.5 rounded-md bg-accent px-3 text-sm font-medium text-accent-foreground transition-colors hover:bg-accent/70 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <Usb className="h-4 w-4" aria-hidden />
            网页刷机
          </Link>
          <a
            href={REPO_URL}
            target="_blank"
            rel="noreferrer"
            className="ml-2 inline-flex h-8 items-center gap-1.5 rounded-md border border-border bg-card px-3 text-sm font-medium shadow-fluent-card transition-colors hover:bg-secondary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <Github className="h-4 w-4" aria-hidden />
            GitHub
          </a>
          <a
            href={RELEASES_URL}
            target="_blank"
            rel="noreferrer"
            className="ml-2 inline-flex h-8 items-center gap-1.5 rounded-md bg-primary px-3.5 text-sm font-medium text-primary-foreground shadow-[0_1px_2px_rgba(0,0,0,0.2)] transition-all hover:bg-accent-foreground active:scale-[0.98] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2"
          >
            <Download className="h-4 w-4" aria-hidden />
            下载
          </a>
        </div>

        <button
          type="button"
          onClick={() => setOpen((v) => !v)}
          aria-expanded={open}
          aria-label={open ? '关闭菜单' : '打开菜单'}
          className="ml-auto inline-flex h-10 w-10 cursor-pointer items-center justify-center rounded-md transition-colors hover:bg-secondary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring lg:hidden"
        >
          {open ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
        </button>
      </nav>

      {open && (
        <div className="border-t border-border bg-background px-4 pb-4 pt-2 lg:hidden">
          {NAV_ITEMS.map((item) => (
            <a
              key={item.href}
              href={item.href}
              onClick={() => setOpen(false)}
              className="block rounded-md px-3 py-2.5 text-sm font-medium text-foreground transition-colors hover:bg-secondary"
            >
              {item.label}
            </a>
          ))}
          <Link
            to="/#flash"
            onClick={() => setOpen(false)}
            className="mt-2 flex h-10 items-center justify-center gap-1.5 rounded-md bg-accent text-sm font-medium text-accent-foreground"
          >
            <Usb className="h-4 w-4" aria-hidden />
            网页刷机（免装软件）
          </Link>
          <div className="mt-2 flex gap-2">
            <a
              href={REPO_URL}
              target="_blank"
              rel="noreferrer"
              className="inline-flex h-10 flex-1 items-center justify-center gap-1.5 rounded-md border border-border bg-card text-sm font-medium"
            >
              <Github className="h-4 w-4" aria-hidden />
              GitHub
            </a>
            <a
              href={RELEASES_URL}
              target="_blank"
              rel="noreferrer"
              className="inline-flex h-10 flex-1 items-center justify-center gap-1.5 rounded-md bg-primary text-sm font-medium text-primary-foreground"
            >
              <Download className="h-4 w-4" aria-hidden />
              下载
            </a>
          </div>
        </div>
      )}
    </header>
  )
}
