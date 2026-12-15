import { describe, expect, it } from 'vitest'
import { apiUrl, cspWithApi } from './env.mjs'

const BASE = "default-src 'self'; connect-src 'self' ipc: http://ipc.localhost; img-src 'self' data: https:"

describe('apiUrl', () => {
  it('needs a value, and says where to set it', () => {
    expect(() => apiUrl('', 'production')).toThrow(/\.env\.production\.local/)
    expect(() => apiUrl(undefined, 'development')).toThrow(/VITE_API_URL is not set/)
  })

  it('rejects text that is not an http(s) URL', () => {
    expect(() => apiUrl('api.example.com/v1', 'production')).toThrow(/not a URL/)
    expect(() => apiUrl('ftp://api.example.com/v1', 'production')).toThrow(/http\(s\)/)
  })

  it('needs https in a release, except for a server on this machine', () => {
    expect(() => apiUrl('http://api.example.com/v1', 'production')).toThrow(/https/)
    expect(apiUrl('http://localhost:8010/v1', 'production')).toBe('http://localhost:8010/v1')
    expect(apiUrl('http://192.168.1.5:8010/v1', 'development')).toBe('http://192.168.1.5:8010/v1')
  })

  it('drops a trailing slash so paths join cleanly', () => {
    expect(apiUrl(' https://api.example.com/v1/ ', 'production')).toBe('https://api.example.com/v1')
  })
})

describe('cspWithApi', () => {
  it("adds the API's origin to connect-src only", () => {
    const csp = cspWithApi(BASE, 'https://api.example.com/v1')
    expect(csp).toContain("connect-src 'self' ipc: http://ipc.localhost https://api.example.com;")
    expect(csp).toContain("img-src 'self' data: https:")
  })

  it('adds it once however often it runs', () => {
    const once = cspWithApi(BASE, 'https://api.example.com/v1')
    expect(cspWithApi(once, 'https://api.example.com/v2')).toBe(once)
  })

  it('creates connect-src when the CSP has none', () => {
    expect(cspWithApi("default-src 'self';", 'http://localhost:8010/v1')).toBe(
      "default-src 'self'; connect-src 'self' http://localhost:8010",
    )
  })
})
