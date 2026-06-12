import { useEffect, useRef } from 'react'
import {
  CandlestickSeries,
  createChart,
  type IChartApi,
  type ISeriesApi,
  type UTCTimestamp,
} from 'lightweight-charts'

import type { OHLCBar } from '../api/types'

export default function PriceChart({ bars }: { bars: OHLCBar[] }) {
  const containerRef = useRef<HTMLDivElement>(null)
  const chartRef = useRef<IChartApi>(null)
  const seriesRef = useRef<ISeriesApi<'Candlestick'>>(null)

  useEffect(() => {
    const container = containerRef.current
    if (!container) return

    const chart = createChart(container, {
      autoSize: true,
      layout: {
        background: { color: 'transparent' },
        textColor: '#5d6b85',
        fontFamily: '"IBM Plex Mono", monospace',
        fontSize: 11,
        attributionLogo: false,
      },
      grid: {
        vertLines: { color: 'rgba(93, 107, 133, 0.12)' },
        horzLines: { color: 'rgba(93, 107, 133, 0.12)' },
      },
      timeScale: { borderColor: '#1c2334', timeVisible: true },
      rightPriceScale: { borderColor: '#1c2334' },
      crosshair: {
        horzLine: { color: '#ffb224', labelBackgroundColor: '#ffb224' },
        vertLine: { color: '#ffb224', labelBackgroundColor: '#ffb224' },
      },
    })
    const series = chart.addSeries(CandlestickSeries, {
      upColor: '#34d399',
      downColor: '#fb7185',
      borderUpColor: '#34d399',
      borderDownColor: '#fb7185',
      wickUpColor: '#34d399',
      wickDownColor: '#fb7185',
    })
    chartRef.current = chart
    seriesRef.current = series
    return () => {
      chart.remove()
      chartRef.current = null
      seriesRef.current = null
    }
  }, [])

  useEffect(() => {
    if (!seriesRef.current || !chartRef.current) return
    seriesRef.current.setData(
      bars.map((b) => ({
        time: (Date.parse(b.timestamp) / 1000) as UTCTimestamp,
        open: Number(b.open),
        high: Number(b.high),
        low: Number(b.low),
        close: Number(b.close),
      })),
    )
    chartRef.current.timeScale().fitContent()
  }, [bars])

  return <div ref={containerRef} className="h-80 w-full" />
}
