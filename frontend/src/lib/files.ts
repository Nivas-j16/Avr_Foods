import { api } from './api'

/** Fetch a file from the API with the auth header and return a local URL for it. */
export async function fetchFileUrl(path: string): Promise<string> {
  const response = await api.get(path, { responseType: 'blob' })
  return URL.createObjectURL(response.data as Blob)
}

/** Download a file from the API (adds the auth header; the browser cannot send it on a plain link). */
export async function downloadFile(path: string, filename: string): Promise<void> {
  const url = await fetchFileUrl(path)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  document.body.appendChild(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
