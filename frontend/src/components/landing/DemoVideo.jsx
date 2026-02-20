import React, { useRef, useEffect, useState } from 'react'
import VideoPlaceholder from './VideoPlaceholder'

export default function DemoVideo({ src, title, poster }) {
  const videoRef = useRef(null)
  const containerRef = useRef(null)
  const [isVisible, setIsVisible] = useState(false)
  const [hasError, setHasError] = useState(false)

  useEffect(() => {
    const el = containerRef.current
    if (!el) return

    const observer = new IntersectionObserver(
      ([entry]) => {
        setIsVisible(entry.isIntersecting)
      },
      { threshold: 0.3 }
    )

    observer.observe(el)
    return () => observer.disconnect()
  }, [])

  // Autoplay/pause based on visibility
  useEffect(() => {
    const video = videoRef.current
    if (!video) return

    if (isVisible) {
      video.play().catch(() => {
        // Autoplay blocked — user will see poster + controls
      })
    } else {
      video.pause()
    }
  }, [isVisible])

  // Fallback: no src or load error
  if (!src || hasError) {
    return <VideoPlaceholder title={title} />
  }

  return (
    <div ref={containerRef} className="demo-video">
      <video
        ref={videoRef}
        className="demo-video__player"
        src={src}
        poster={poster}
        muted
        loop
        playsInline
        preload="none"
        onError={() => setHasError(true)}
      />
    </div>
  )
}
