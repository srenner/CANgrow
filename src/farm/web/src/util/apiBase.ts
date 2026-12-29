function apiHost(): string {
  if (typeof window === 'undefined') return 'localhost'
  return window.location.hostname || 'localhost'
}

export const API_HOST = apiHost()
export const API_HTTP_BASE = `http://${API_HOST}:8000`
export const API_WS_BASE = `ws://${API_HOST}:8000`
