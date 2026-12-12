'use client';

import { lazy, Suspense, useEffect, useRef, useState } from 'react';
import styles from './dot-field.module.css';

const DotField = lazy(() => import('./DotField/DotField'));

export default function DotBackdrop() {
  const backdropRef = useRef<HTMLDivElement>(null);
  const [enabled, setEnabled] = useState(false);

  useEffect(() => {
    const backdrop = backdropRef.current;
    if (!backdrop || !window.IntersectionObserver || !window.ResizeObserver) return;

    const motion = window.matchMedia('(prefers-reduced-motion: reduce)');
    let inView = false;
    let activated = false;

    function update() {
      if (motion.matches) {
        activated = false;
      } else if (inView && document.visibilityState === 'visible') {
        activated = true;
      }
      // Once active, DotField pauses its own renderer while the hero is hidden.
      setEnabled(activated);
    }

    const observer = new IntersectionObserver(([entry]) => {
      inView = entry.isIntersecting;
      update();
    });
    observer.observe(backdrop);
    motion.addEventListener('change', update);
    document.addEventListener('visibilitychange', update);
    return () => {
      observer.disconnect();
      motion.removeEventListener('change', update);
      document.removeEventListener('visibilitychange', update);
    };
  }, []);

  return (
    <div ref={backdropRef} className={styles.backdrop} aria-hidden="true">
      {enabled && (
        <Suspense fallback={null}>
          <DotField
            gradientFrom="#5227FF"
            gradientTo="#FF9FFC"
            gradientAngle={135}
            dotRadius={1.15}
            dotSpacing={19}
            pattern="grid"
            cursorRadius={220}
            bulgeStrength={0.45}
            twist={8}
            glowColor="#B8A5FF"
            glowRadius={150}
            glowIntensity={0.65}
            baseOpacity={0.46}
            waveAmplitude={3}
            speed={0.4}
            interactive
            holdToZoom={false}
            intro
            maxDevicePixelRatio={1.5}
          />
        </Suspense>
      )}
    </div>
  );
}
