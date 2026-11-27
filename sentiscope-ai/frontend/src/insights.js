export function groupDaily(daily, period) {
  if (period === 'daily') return daily
  const groups = new Map()
  for (const item of daily) {
    const date = new Date(`${item.date}T00:00:00Z`)
    if (period === 'weekly') date.setUTCDate(date.getUTCDate() - (date.getUTCDay() + 6) % 7)
    else if (period === 'monthly') date.setUTCDate(1)
    const key = date.toISOString().slice(0, 10)
    if (!groups.has(key)) groups.set(key, { date: key, positive: 0, neutral: 0, negative: 0, total: 0 })
    const group = groups.get(key)
    for (const field of ['positive', 'neutral', 'negative', 'total']) group[field] += item[field]
  }
  return [...groups.values()].sort((a, b) => a.date.localeCompare(b.date))
}

