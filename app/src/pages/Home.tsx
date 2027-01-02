import Navbar from '@/sections/Navbar'
import Hero from '@/sections/Hero'
import ErgoShowcase from '@/sections/ErgoShowcase'
import Architecture from '@/sections/Architecture'
import Features from '@/sections/Features'
import Showcase from '@/sections/Showcase'
import Protocol from '@/sections/Protocol'
import Download from '@/sections/Download'
import Faq from '@/sections/Faq'
import Footer from '@/sections/Footer'

export default function Home() {
  return (
    <>
      <Navbar />
      <main>
        <Hero />
        <ErgoShowcase />
        <Showcase />
        <Architecture />
        <Features />
        <Protocol />
        <Download />
        <Faq />
      </main>
      <Footer />
    </>
  )
}
