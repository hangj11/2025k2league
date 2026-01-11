import { MetadataRoute } from 'next'

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: 'K리그 AI 인사이트',
    short_name: 'K리그 AI',
    description: 'AI 기반 K리그 경기 분석, 실시간 통계, 전술 인사이트를 제공하는 팬 서비스 앱',
    start_url: '/',
    display: 'standalone',
    background_color: '#ffffff',
    theme_color: '#4a148c',
    orientation: 'portrait-primary',
    icons: [
      {
        src: '/icon-light-32x32.png',
        sizes: '32x32',
        type: 'image/png',
        purpose: 'any maskable',
      },
      {
        src: '/icon-dark-32x32.png',
        sizes: '32x32',
        type: 'image/png',
        purpose: 'any maskable',
      },
      {
        src: '/apple-icon.png',
        sizes: '180x180',
        type: 'image/png',
        purpose: 'any maskable',
      },
    ],
    categories: ['sports', 'entertainment'],
    shortcuts: [
      {
        name: '최근 경기',
        short_name: '경기',
        description: '최근 경기 결과 보기',
        url: '/',
        icons: [{ src: '/icon-light-32x32.png', sizes: '32x32' }],
      },
    ],
  }
}


