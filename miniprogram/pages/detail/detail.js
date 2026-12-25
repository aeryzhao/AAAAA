// pages/detail/detail.js
const { getSpotLatLng, buildCityAverages, openBaike } = require('../../utils/util')
const { provinceCenters, cityCenters } = require('../../data/spots')
const visit = require('../../utils/visit')

const app = getApp()

function buildShareTitle(spot) {
  if (!spot || !spot.name) return '5A景区大全'
  const location = [spot.province, spot.city].filter(Boolean).join(' · ')
  return location ? `${spot.name}｜${location}｜5A景区大全` : `${spot.name}｜5A景区大全`
}

Page({
  data: {
    spot: null,
    coord: null,
    visited: false,
    wish: false,
    nextRandomPicking: false
  },

  onLoad(options) {
    wx.showShareMenu({ menus: ['shareAppMessage', 'shareTimeline'] })

    const index = parseInt(options.index, 10)
    const spot = app.globalData.spots[index]
    if (!spot) return

    this.spotIndex = index
    const cityAverages = buildCityAverages(app.globalData.spots)
    const coord = getSpotLatLng(spot, cityAverages, cityCenters, provinceCenters)

    const visitState = app.globalData.visit
    this.setData({
      spot,
      coord: {
        lat: coord.lat.toFixed(3),
        lng: coord.lng.toFixed(3),
        source: coord.source
      },
      visited: visit.has(visitState, spot.name, 'visited'),
      wish: visit.has(visitState, spot.name, 'wish')
    })

    wx.setNavigationBarTitle({ title: spot.name })
  },

  onUnload() {
    clearTimeout(this._randomTimer)
  },

  onShareAppMessage() {
    const { spot } = this.data
    if (!spot || !Number.isInteger(this.spotIndex)) {
      return {
        title: '5A景区大全',
        path: '/pages/index/index'
      }
    }

    return {
      title: buildShareTitle(spot),
      path: `/pages/detail/detail?index=${this.spotIndex}`
    }
  },

  onShareTimeline() {
    const { spot } = this.data
    if (!spot || !Number.isInteger(this.spotIndex)) {
      return { title: '5A景区大全', query: '' }
    }

    return {
      title: buildShareTitle(spot),
      query: `index=${this.spotIndex}`
    }
  },

  toggleVisited() {
    this._toggleVisit('visited')
  },

  toggleWish() {
    this._toggleVisit('wish')
  },

  _toggleVisit(kind) {
    const { spot } = this.data
    if (!spot) return
    visit.toggle(app.globalData.visit, spot.name, kind)
    this.setData({
      visited: visit.has(app.globalData.visit, spot.name, 'visited'),
      wish: visit.has(app.globalData.visit, spot.name, 'wish')
    })
  },

  nextRandom() {
    if (this._randomBusy) return
    const all = app.globalData.spots || []
    const { spot } = this.data
    if (!spot || all.length < 2) return
    let pool = app.globalData.randomPool && app.globalData.randomPool.length ? app.globalData.randomPool : all
    pool = pool.filter(function (s) { return s.name !== spot.name })
    if (!pool.length) pool = all.filter(function (s) { return s.name !== spot.name })
    if (!pool.length) return
    const next = pool[Math.floor(Math.random() * pool.length)]
    const index = all.indexOf(next)
    if (index < 0) return
    this._randomBusy = true
    this.setData({ nextRandomPicking: true })
    if (wx.vibrateShort) {
      try { wx.vibrateShort({ type: 'light' }) } catch (e) {}
    }
    clearTimeout(this._randomTimer)
    this._randomTimer = setTimeout(() => {
      this._randomBusy = false
      this.setData({ nextRandomPicking: false })
      wx.redirectTo({ url: '/pages/detail/detail?index=' + index })
    }, 260)
  },

  openBaike() {
    const { spot } = this.data
    openBaike(spot.name, app.globalData.baikeUrls)
  },

  openMap() {
    const { spot, coord } = this.data
    wx.openLocation({
      latitude: parseFloat(coord.lat),
      longitude: parseFloat(coord.lng),
      name: spot.name,
      scale: 12
    })
  }
})
