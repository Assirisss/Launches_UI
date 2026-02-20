import React, { useEffect, useRef } from 'react'
import LandingHeader from './LandingHeader'
import LandingHero from './LandingHero'
import LandingFeatures from './LandingFeatures'
import LandingPricing from './LandingPricing'
import LandingCTA from './LandingCTA'
import LandingFooter from './LandingFooter'
import './LandingPage.css'

export default function LandingPage() {
  const mainRef = useRef(null)

  useEffect(() => {
    const els = mainRef.current?.querySelectorAll('[data-reveal]')
    if (!els) return

    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add('visible')
            observer.unobserve(entry.target)
          }
        })
      },
      { threshold: 0.12, rootMargin: '0px 0px -40px 0px' }
    )

    els.forEach((el) => observer.observe(el))
    return () => observer.disconnect()
  }, [])

  return (
    <div className="landing" ref={mainRef}>
      <LandingHeader />
      <LandingHero />
      <LandingFeatures />
      <LandingPricing />
      <LandingCTA />
      <LandingFooter />
    </div>
  )
}
