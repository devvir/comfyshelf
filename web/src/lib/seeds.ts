/** Seeds and ranges as typed in the filter: "2-8,100,2300-2400" (a trailing comma is fine while typing). */
export const seedsOk = (v: string) => /^\s*(\d+\s*(-\s*\d+\s*)?)?(,\s*(\d+\s*(-\s*\d+\s*)?)?)*$/.test(v);
export const tidySeeds = (v: string) => v.replace(/\s+/g, '').replace(/,+$/, '');
/** Decimal values and ranges, as the LoRA strength filter takes them: "0.2, 0-0.3, -1..-0.5". */
const SPAN = String.raw`\s*-?\d*\.?\d+\s*((-|\.\.|to)\s*-?\d*\.?\d+\s*)?`;
export const spansOk = (v: string) => new RegExp(`^(${SPAN})?(,(${SPAN})?)*\\s*$`).test(v);
