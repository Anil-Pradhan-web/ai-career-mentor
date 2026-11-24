/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_API_URL?: string
  readonly VITE_WS_URL?: string
  readonly VITE_GOOGLE_CLIENT_ID?: string
  readonly NEXT_PUBLIC_API_URL?: string
  readonly NEXT_PUBLIC_WS_URL?: string
  readonly NEXT_PUBLIC_GOOGLE_CLIENT_ID?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}

declare namespace NodeJS {
  interface ProcessEnv {
    [key: string]: string | undefined
    NEXT_PUBLIC_API_URL?: string
    NEXT_PUBLIC_WS_URL?: string
    NEXT_PUBLIC_GOOGLE_CLIENT_ID?: string
    NODE_ENV?: string
  }
}

declare const process: {
  env: NodeJS.ProcessEnv
}
