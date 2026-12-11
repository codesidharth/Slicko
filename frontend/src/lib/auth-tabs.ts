export type AuthMethod = 'email' | 'phone'

export const tabId = (prefix: string, method: AuthMethod) => `${prefix}-tab-${method}`
export const panelId = (prefix: string) => `${prefix}-panel`
