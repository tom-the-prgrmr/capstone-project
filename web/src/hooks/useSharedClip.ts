import { useEffect } from 'react'

/**
 * Mở app bằng nút "Chia sẻ" một video trong thư viện ảnh (Android, app đã cài): service worker giữ video
 * trong cache rồi mở /?shared=1; hook này lấy video ra và bắt đầu kiểm tra.
 */
export function useSharedClip(onClip: (file: File) => void) {
  useEffect(() => {
    const url = new URL(window.location.href)
    if (url.searchParams.get('shared') !== '1' || !('caches' in window)) return
    // bỏ ?shared=1 để tải lại trang không chạy lại
    window.history.replaceState(null, '', url.pathname)
    void (async () => {
      const cache = await caches.open('shared-clip')
      const response = await cache.match('/shared-clip')
      if (!response) return
      await cache.delete('/shared-clip')
      const name = decodeURIComponent(response.headers.get('X-File-Name') ?? 'video')
      const blob = await response.blob()
      onClip(new File([blob], name, { type: blob.type }))
    })()
  }, [onClip])
}
