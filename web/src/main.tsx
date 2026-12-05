import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { createBrowserRouter, RouterProvider } from 'react-router'
import AppLayout from './components/layout/AppLayout'
import './index.css'
import NotFoundPage from './pages/NotFoundPage'
import { routes } from './routes'

const router = createBrowserRouter([
  {
    element: <AppLayout />,
    children: [...routes.map(({ path, element }) => ({ path, element })), { path: '*', element: <NotFoundPage /> }],
  },
])

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <RouterProvider router={router} />
  </StrictMode>,
)
