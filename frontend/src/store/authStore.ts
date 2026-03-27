import { create } from 'zustand'
import { authApi, tokenStore } from '../lib/api'
import type { User } from '../types'

interface AuthState {
  user: User | null
  loading: boolean
  initialized: boolean
  login: (email: string, password: string) => Promise<void>
  logout: () => Promise<void>
  fetchMe: () => Promise<void>
}

export const useAuthStore = create<AuthState>((set) => ({
  user: null,
  loading: false,
  initialized: false,

  login: async (email, password) => {
    set({ loading: true })
    try {
      const tokens = await authApi.login(email, password)
      tokenStore.set(tokens.access_token, tokens.refresh_token)
      const user = await authApi.me()
      set({ user, loading: false })
    } catch (err) {
      set({ loading: false })
      throw err
    }
  },

  logout: async () => {
    try { await authApi.logout() } catch { /* ignore */ }
    tokenStore.clear()
    set({ user: null })
  },

  fetchMe: async () => {
    if (!tokenStore.getAccess()) { set({ initialized: true }); return }
    try {
      const user = await authApi.me()
      set({ user, initialized: true })
    } catch {
      tokenStore.clear()
      set({ user: null, initialized: true })
    }
  },
}))
