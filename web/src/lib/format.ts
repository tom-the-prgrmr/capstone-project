const number = (digits: number) =>
  new Intl.NumberFormat('vi-VN', { minimumFractionDigits: digits, maximumFractionDigits: digits })

export const formatCount = (value: number) => number(0).format(value)
export const formatScore = (value: number, digits = 3) => number(digits).format(value)
export const formatPercent = (value: number) => `${number(1).format(value * 100)}%`
export const formatMinutes = (seconds: number) => `${number(0).format(seconds / 60)} phút`
