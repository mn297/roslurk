/**
 * Rank element ids once for the life of the page, so a card, frame or line keeps its place in the layout's input.
 *
 * ELK's model order keeps the picture stable only while the input order is stable, and a new element must come after
 * the old ones.
 */

/** Give each id a fixed integer for the life of the page; a new id gets the next integer. */
export class OrderRegistry {
  private ranks = new Map<string, number>()

  rank(id: string): number {
    let rank = this.ranks.get(id)
    if (rank === undefined) {
      rank = this.ranks.size
      this.ranks.set(id, rank)
    }
    return rank
  }
}
