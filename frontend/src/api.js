export async function request(path, { body, method = 'GET', signal } = {}) {
  const response = await fetch(`/api${path}`, {
    method,
    signal,
    headers: body ? { 'Content-Type': 'application/json' } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  })

  if (response.status === 204) return

  const data = await response.json().catch(() => null)
  if (!response.ok) {
    const detail = data?.detail
    if (Array.isArray(detail)) {
      const amountError = detail.find(error =>
        error?.type === 'greater_than' && error.loc?.[0] === 'body' && error.loc?.[1] === 'amount',
      )
      if (typeof amountError?.msg === 'string') throw new Error(amountError.msg)
    }
    throw new Error(typeof detail === 'string' ? detail : '请求失败，请检查输入和后端服务。')
  }
  return data
}
