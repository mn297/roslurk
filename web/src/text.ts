/** Small text helpers that the page's modules share: string order, counted nouns and the last part of a name. */

/** Order two strings by UTF-16 code unit, not by the browser's locale. */
export const compare = (a: string, b: string) => (a < b ? -1 : a > b ? 1 : 0)

/** Count a noun: `1 node`, `2 nodes`; `words` names an irregular plural. */
export const plural = (n: number, word: string, words = word + 's') => `${n} ${n === 1 ? word : words}`

/** Give the part of a ROS name after its last `/`. */
export const lastSegment = (path: string) => path.slice(path.lastIndexOf('/') + 1)
