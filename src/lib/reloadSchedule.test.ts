import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { createReloadSchedule } from './reloadSchedule'

beforeEach(() => void vi.useFakeTimers())
afterEach(() => void vi.useRealTimers())

it('reloads quickly for the first live event, then at most every 5 seconds, and never misses the last one', () => {
  const reload = vi.fn()
  const schedule = createReloadSchedule(reload)
  schedule.afterLiveEvent('b')
  vi.advanceTimersByTime(120)
  expect(reload).toHaveBeenCalledTimes(1)
  for (let i = 0; i < 49; i++) {
    schedule.afterLiveEvent('b')
    vi.advanceTimersByTime(100)
  }
  expect(reload).toHaveBeenCalledTimes(1)
  vi.advanceTimersByTime(5000)
  expect(reload).toHaveBeenCalledTimes(2)
})

it('does not make your own change wait for the live events', () => {
  const reload = vi.fn()
  const schedule = createReloadSchedule(reload)
  schedule.afterLiveEvent('b')
  vi.advanceTimersByTime(120)
  schedule.afterLiveEvent('b')
  schedule.soon('b')
  vi.advanceTimersByTime(120)
  expect(reload).toHaveBeenCalledTimes(2)
  vi.advanceTimersByTime(10_000)
  expect(reload).toHaveBeenCalledTimes(2)
})

it('keeps boards apart', () => {
  const reload = vi.fn()
  const schedule = createReloadSchedule(reload)
  schedule.soon('a')
  schedule.soon('b')
  vi.advanceTimersByTime(120)
  expect(reload.mock.calls).toEqual([['a'], ['b']])
})
