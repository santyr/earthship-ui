import { createHash } from 'node:crypto'

const labels = [
  ['Last statistics', 'aaef4967667fb6e5d0cfd3e3824f3463bbbdac15859bc40af626230b251a3807', 'LoRaWAN_Last_Statistics_Display'],
  ['Report age', 'e65cbb0654760d47c184c8abf75a0f0ce1083a1c17418e006d4ae7f5da41fff9', 'LoRaWAN_Statistics_Age_Display'],
]

export function migrateLoRaWanDisplay(original) {
  if (original?.uid !== 'lorawan' || Buffer.byteLength(JSON.stringify(original)) > 65536) throw Error('Identified bounded LoRaWAN page required')
  const component = structuredClone(original)
  const block = component.slots?.default?.[0]
  const list = block?.slots?.default?.[0]
  const rows = list?.slots?.default
  if (block?.component !== 'oh-block' || list?.component !== 'oh-list-card' || !Array.isArray(rows)) throw Error('Unrecognized LoRaWAN layout')
  for (const [title, hash, item] of labels) {
    const matches = rows.filter(row => row?.component === 'oh-list-item' && row.config?.title === title)
    if (matches.length !== 1 || typeof matches[0].config.after !== 'string' ||
        createHash('sha256').update(matches[0].config.after).digest('hex') !== hash) throw Error('Unrecognized LoRaWAN display calculation')
    matches[0].config.after = '=items.' + item + '.state'
  }
  return { component }
}
