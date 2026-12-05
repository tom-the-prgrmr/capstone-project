import { useEffect, useState } from 'react'

interface FetchState<T> {
  data: T | null
  error: string | null
  loading: boolean
}

/** Gọi `load` khi trang mở, và lặp lại sau mỗi `refreshMs` nếu có. */
export function useFetch<T>(load: () => Promise<T>, refreshMs?: number): FetchState<T> {
  const [state, setState] = useState<FetchState<T>>({ data: null, error: null, loading: true })

  useEffect(() => {
    let cancelled = false
    const run = () =>
      load()
        .then((data) => !cancelled && setState({ data, error: null, loading: false }))
        .catch((error: Error) => !cancelled && setState((old) => ({ ...old, error: error.message, loading: false })))
    void run()
    const timer = refreshMs ? setInterval(run, refreshMs) : undefined
    return () => {
      cancelled = true
      clearInterval(timer)
    }
  }, [load, refreshMs])

  return state
}
