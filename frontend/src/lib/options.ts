import type { Option } from '../components/Select'

export const FORMAT_OPTIONS: Option[] = [
  { value: '', label: 'All formats' },
  ...['Test', 'ODI', 'T20', 'IT20', 'ODM', 'MDM'].map((f) => ({ value: f, label: f })),
]

export const GENDER_OPTIONS: Option[] = [
  { value: '', label: "Men's & women's" },
  { value: 'male', label: "Men's" },
  { value: 'female', label: "Women's" },
]
