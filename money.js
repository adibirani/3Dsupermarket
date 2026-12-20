export function formatMoney(amount, currency='IRR') {
  if (currency === 'IRR') return `${new Intl.NumberFormat('fa-IR').format(amount)} ریال`;
  return new Intl.NumberFormat('fa-IR', {style:'currency', currency}).format(amount / 100);
}
