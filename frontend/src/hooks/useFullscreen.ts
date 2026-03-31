import { useEffect, useRef, useState } from "react";

export function useFullscreen<T extends HTMLElement>() {
  const elementRef = useRef<T | null>(null);
  const [isFullscreen, setIsFullscreen] = useState(false);

  useEffect(() => {
    const handleChange = () => {
      setIsFullscreen(document.fullscreenElement === elementRef.current);
    };

    document.addEventListener("fullscreenchange", handleChange);
    return () => document.removeEventListener("fullscreenchange", handleChange);
  }, []);

  const toggleFullscreen = async () => {
    if (!elementRef.current) {
      return;
    }

    if (document.fullscreenElement === elementRef.current) {
      await document.exitFullscreen();
      return;
    }

    await elementRef.current.requestFullscreen();
  };

  return {
    elementRef,
    isFullscreen,
    toggleFullscreen,
  };
}
