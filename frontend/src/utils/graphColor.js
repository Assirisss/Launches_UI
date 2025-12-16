const DEFAULT_NODE_COLOR = '#5D6D7E'

const TYPE_SYNONYMS = {
  unknown: 'unknown',
  未知: 'unknown',
  other: 'other',
  其它: 'other',
  concept: 'concept',
  object: 'concept',
  type: 'concept',
  category: 'concept',
  method: 'method',
  process: 'method',
  organization: 'organization',
  org: 'organization',
  company: 'organization',
  person: 'person',
  people: 'person',
  human: 'person',
  location: 'location',
  geography: 'location',
  geo: 'location',
  place: 'location',
  event: 'event',
  activity: 'event',
  artifact: 'artifact',
  technology: 'artifact',
  product: 'artifact',
  content: 'content',
  book: 'content',
  data: 'data',
  document: 'document',
}

const NODE_TYPE_COLORS = {
  person: '#4169E1',
  organization: '#00cc00',
  location: '#cf6d17',
  event: '#00bfa0',
  concept: '#e3493b',
  method: '#b71c1c',
  content: '#0f558a',
  data: '#0000ff',
  artifact: '#4421af',
  document: '#50C878',
  other: '#f4d371',
  unknown: '#b0b0b0'
}

const EXTENDED_COLORS = [
  '#84a3e1',
  '#5a2c6d',
  '#2F4F4F',
  '#003366',
  '#9b3a31',
  '#00CED1',
  '#b300b3',
  '#0f705d',
  '#ff99cc',
  '#6ef7b3',
  '#cd071e'
]

const PREDEFINED_COLOR_SET = new Set(Object.values(NODE_TYPE_COLORS))

export const resolveNodeColor = (nodeType, currentMap = new Map()) => {
  const typeColorMap = currentMap instanceof Map ? currentMap : new Map()
  const normalizedType = nodeType ? nodeType.toLowerCase() : 'unknown'
  const standardType = TYPE_SYNONYMS[normalizedType]
  const cacheKey = standardType || normalizedType

  if (typeColorMap.has(cacheKey)) {
    return {
      color: typeColorMap.get(cacheKey) || DEFAULT_NODE_COLOR,
      map: typeColorMap,
      updated: false
    }
  }

  if (standardType) {
    const color = NODE_TYPE_COLORS[standardType] || DEFAULT_NODE_COLOR
    const newMap = new Map(typeColorMap)
    newMap.set(standardType, color)
    return {
      color,
      map: newMap,
      updated: true
    }
  }

  const usedExtendedColors = new Set(
    Array.from(typeColorMap.values()).filter((color) => !PREDEFINED_COLOR_SET.has(color))
  )

  const unusedColor = EXTENDED_COLORS.find((color) => !usedExtendedColors.has(color))
  const color = unusedColor || DEFAULT_NODE_COLOR

  const newMap = new Map(typeColorMap)
  newMap.set(normalizedType, color)

  return {
    color,
    map: newMap,
    updated: true
  }
}

export { DEFAULT_NODE_COLOR }

