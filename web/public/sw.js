// Service worker: chỉ để cài web thành app trên điện thoại và nhận video được chia sẻ vào app (Android).
// Không lưu trang để chạy offline: app cần server để chấm điểm.
const SHARE_CACHE = 'shared-clip'

self.addEventListener('install', () => self.skipWaiting())
self.addEventListener('activate', (event) => event.waitUntil(self.clients.claim()))

self.addEventListener('fetch', (event) => {
  const url = new URL(event.request.url)
  if (event.request.method !== 'POST' || url.pathname !== '/share-target') return
  event.respondWith(
    (async () => {
      const form = await event.request.formData()
      const clip = form.get('clip')
      if (clip instanceof File) {
        // giữ tạm trong trình duyệt tới khi trang Cuộc gọi lấy ra; không gửi lên server
        const cache = await caches.open(SHARE_CACHE)
        await cache.put('/shared-clip', new Response(clip, { headers: { 'Content-Type': clip.type, 'X-File-Name': encodeURIComponent(clip.name) } }))
      }
      return Response.redirect('/?shared=1', 303)
    })(),
  )
})
