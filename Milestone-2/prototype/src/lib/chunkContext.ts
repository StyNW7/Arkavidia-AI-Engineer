import { createContext, useContext } from 'react'
import type { RetrievalRow } from './types'

export interface ChunkRequest {
  id: string
  row?: RetrievalRow
  facet?: string
}

/** Membuka lembar baca chunk dari mana saja di halaman. */
export const ChunkContext = createContext<(req: ChunkRequest) => void>(() => {})
export const useOpenChunk = () => useContext(ChunkContext)
