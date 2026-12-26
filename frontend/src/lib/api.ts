/** Send a request to Athena. If the login has expired, show the login page. */
export async function api(path: string, options?: RequestInit): Promise<Response> {
  const response = await fetch(path, options)
  if (response.status === 401) location.reload()
  return response
}
