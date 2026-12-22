export async function request(action: string, data: unknown = {}) {
  const res = await fetch("/api/" + action, {
    method: "POST",
    headers: { "content-type": "application/json", "x-local": "1" },
    body: JSON.stringify(data),
  });
  const result = await res.json();
  if (!res.ok) {
    throw Error(result.detail);
  }
  return result;
}
