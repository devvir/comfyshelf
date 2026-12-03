/** Seeds and ranges as typed in the filter: "2-8,100,2300-2400" (a trailing comma is fine while typing). */
export const seedsOk = (v: string) => /^\s*(\d+\s*(-\s*\d+\s*)?)?(,\s*(\d+\s*(-\s*\d+\s*)?)?)*$/.test(v);
export const tidySeeds = (v: string) => v.replace(/\s+/g, '').replace(/,+$/, '');
