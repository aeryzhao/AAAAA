// pages/index/index.js
const { filterSpots, buildCityAverages, getSpotLatLng, openBaike } = require('../../utils/util')
const visit = require('../../utils/visit')

const app = getApp()
const ITEMS_PER_PAGE = 20
const SORT_OPTIONS = [
  { value: 'default', label: '默认排序' },
  { value: 'year-desc', label: '最新入选' },
  { value: 'year-asc', label: '入选最早' },
  { value: 'province', label: '按省份' },
  { value: 'name', label: '按名称' }
]
const SORT_LABELS = SORT_OPTIONS.map(function (o) { return o.label })
const VISIT_FILTERS = ['', 'visited', 'wish', 'unvisited']

function decodeValue(value) {
  if (typeof value !== 'string') return ''
  if (!/%[0-9a-fA-F]{2}/.test(value)) return value
  try { return decodeURIComponent(value) } catch (e) { return value }
}

function sortSpots(list, mode) {
  if (mode === 'default' || list.length < 2) return list
  const arr = list.slice()
  const byName = function (a, b) { return a.name.localeCompare(b.name, 'zh', { numeric: true }) }
  if (mode === 'year-desc') arr.sort(function (a, b) { return b.year - a.year || byName(a, b) })
  else if (mode === 'year-asc') arr.sort(function (a, b) { return a.year - b.year || byName(a, b) })
  else if (mode === 'province') arr.sort(function (a, b) { return a.province.localeCompare(b.province, 'zh') || b.year - a.year || byName(a, b) })
  else if (mode === 'name') arr.sort(byName)
  return arr
}

Page({
  data: {
    // 筛选
    keyword: '',
    provinceIndex: 0,
    categoryIndex: 0,
    yearIndex: 0,
    provinceOptions: ['全部省份'],
    categoryOptions: ['全部类别'],
    yearOptions: ['全部年份'],
    // 我的足迹
    visitFilter: '',
    visitedCount: 0,
    visitedProvinceCount: 0,
    wishCount: 0,
    totalSpots: 0,
    // 排序
    sortIndex: 0,
    sortOptions: SORT_LABELS,
    // 列表
    displayList: [],
    filteredCount: 0,
    currentPage: 1,
    totalPages: 1,
    hasFilter: false,
    randomPicking: false
  },

  onLoad(options) {
    wx.showShareMenu({ menus: ['shareAppMessage', 'shareTimeline'] })
    console.log('[Index] onLoad 开始')
    this._initialQuery = options || {}
    this.initData()
  },

  // 分享时带上当前筛选、足迹筛选和排序；进入页面时自动恢复
  buildShareQuery() {
    const d = this.data
    const parts = []
    if (d.provinceIndex > 0 && d.provinceOptions[d.provinceIndex]) {
      parts.push('province=' + encodeURIComponent(d.provinceOptions[d.provinceIndex]))
    }
    if (d.categoryIndex > 0 && d.categoryOptions[d.categoryIndex]) {
      parts.push('category=' + encodeURIComponent(d.categoryOptions[d.categoryIndex]))
    }
    if (d.yearIndex > 0 && d.yearOptions[d.yearIndex]) {
      parts.push('year=' + encodeURIComponent(String(d.yearOptions[d.yearIndex]).replace('年', '')))
    }
    if (d.keyword && d.keyword.trim()) parts.push('keyword=' + encodeURIComponent(d.keyword.trim()))
    if (d.visitFilter) parts.push('visit=' + encodeURIComponent(d.visitFilter))
    if (d.sortIndex > 0 && SORT_OPTIONS[d.sortIndex]) parts.push('sort=' + encodeURIComponent(SORT_OPTIONS[d.sortIndex].value))
    return parts.join('&')
  },

  onShareAppMessage() {
    const query = this.buildShareQuery()
    return {
      title: '5A景区大全｜全国景区列表',
      path: '/pages/index/index' + (query ? '?' + query : '')
    }
  },

  onShareTimeline() {
    return {
      title: '5A景区大全｜全国景区列表',
      query: this.buildShareQuery()
    }
  },

  onHide() {
    if (this._randomBusy) {
      clearTimeout(this._randomTimer)
      this._randomBusy = false
      this.setData({ randomPicking: false })
    }
  },

  onShow() {
    // 每次显示页面时检查数据（处理异步加载的情况）
    if (this.data.displayList.length === 0 && app.globalData.spots.length > 0) {
      this.initData()
    } else if (this.data.displayList.length > 0) {
      // 从详情页返回后，刷新“去过 / 想去”状态和足迹统计
      this.applyFilter()
    }
  },

  onUnload() {
    clearTimeout(this._randomTimer)
  },

  initData() {
    const { spots, provinces, categories, years } = app.globalData
    console.log('[Index] initData: spots数量 =', spots.length)

    if (spots.length === 0) {
      console.warn('[Index] spots为空，延迟重试')
      setTimeout(() => this.initData(), 100)
      return
    }

    const provinceOptions = ['全部省份', ...provinces]
    const categoryOptions = ['全部类别', ...categories]
    const yearOptions = ['全部年份', ...years.map(function (y) { return y + '年' })]
    const next = {
      provinceOptions: provinceOptions,
      categoryOptions: categoryOptions,
      yearOptions: yearOptions,
      totalSpots: spots.length,
      sortOptions: SORT_LABELS
    }

    // 从分享链接进入时恢复筛选条件
    const q = this._initialQuery || {}
    if (q.province) {
      const i = provinceOptions.indexOf(decodeValue(q.province))
      if (i > 0) next.provinceIndex = i
    }
    if (q.category) {
      const i = categoryOptions.indexOf(decodeValue(q.category))
      if (i > 0) next.categoryIndex = i
    }
    if (q.year) {
      const y = decodeValue(q.year).replace(/年$/, '')
      const i = yearOptions.indexOf(y + '年')
      if (i > 0) next.yearIndex = i
    }
    if (q.keyword) next.keyword = decodeValue(q.keyword)
    if (q.visit && VISIT_FILTERS.indexOf(decodeValue(q.visit)) >= 0) next.visitFilter = decodeValue(q.visit)
    if (q.sort) {
      const si = SORT_OPTIONS.findIndex(function (o) { return o.value === decodeValue(q.sort) })
      if (si > 0) next.sortIndex = si
    }
    this._initialQuery = null

    this.setData(next)
    this.applyFilter()
  },

  // 搜索
  onSearchInput(e) {
    this._searchTimer && clearTimeout(this._searchTimer)
    this._searchTimer = setTimeout(() => {
      this.setData({ keyword: e.detail.value, currentPage: 1 })
      this.applyFilter()
    }, 300)
  },

  clearSearch() {
    this.setData({ keyword: '', currentPage: 1 })
    this.applyFilter()
  },

  // 筛选
  onProvinceChange(e) {
    this.setData({ provinceIndex: Number(e.detail.value) || 0, currentPage: 1 })
    this.applyFilter()
  },

  onCategoryChange(e) {
    this.setData({ categoryIndex: Number(e.detail.value) || 0, currentPage: 1 })
    this.applyFilter()
  },

  onYearChange(e) {
    this.setData({ yearIndex: Number(e.detail.value) || 0, currentPage: 1 })
    this.applyFilter()
  },

  onVisitFilterTap(e) {
    const value = e.currentTarget.dataset.value || ''
    this.setData({ visitFilter: value, currentPage: 1 })
    this.applyFilter()
  },

  onSortChange(e) {
    this.setData({ sortIndex: Number(e.detail.value) || 0, currentPage: 1 })
    this.applyFilter()
  },

  toggleVisited(e) {
    this._toggleVisit(e, 'visited')
  },

  toggleWish(e) {
    this._toggleVisit(e, 'wish')
  },

  _toggleVisit(e, kind) {
    const index = Number(e.currentTarget.dataset.index)
    const spot = app.globalData.spots[index]
    if (!spot) return
    visit.toggle(app.globalData.visit, spot.name, kind)
    this.applyFilter()
  },

  // 应用筛选
  applyFilter() {
    const { spots } = app.globalData
    const { provinceIndex, categoryIndex, yearIndex, keyword, currentPage, visitFilter, sortIndex } = this.data
    const { provinceOptions, categoryOptions, yearOptions } = this.data
    const state = app.globalData.visit || { visited: [], wish: [] }
    const visitedSet = {}
    const wishSet = {}
    state.visited.forEach(function (n) { visitedSet[n] = true })
    state.wish.forEach(function (n) { wishSet[n] = true })

    console.log('[Index] applyFilter: spots =', spots.length, 'province =', provinceOptions[provinceIndex])

    const vf = VISIT_FILTERS.indexOf(visitFilter) >= 0 ? visitFilter : ''
    let filtered = filterSpots(spots, {
      province: provinceOptions[provinceIndex],
      category: categoryOptions[categoryIndex],
      year: yearOptions[yearIndex] === '全部年份' ? '全部' : yearOptions[yearIndex].replace('年', ''),
      keyword: keyword
    })
    if (vf === 'visited') filtered = filtered.filter(function (spot) { return !!visitedSet[spot.name] })
    if (vf === 'wish') filtered = filtered.filter(function (spot) { return !!wishSet[spot.name] })
    if (vf === 'unvisited') filtered = filtered.filter(function (spot) { return !visitedSet[spot.name] })

    const sortValue = SORT_OPTIONS[sortIndex] ? SORT_OPTIONS[sortIndex].value : 'default'
    filtered = sortSpots(filtered, sortValue)
    console.log('[Index] applyFilter: filtered =', filtered.length)
    this._filteredSpots = filtered
    app.globalData.randomPool = filtered

    const totalPages = Math.max(1, Math.ceil(filtered.length / ITEMS_PER_PAGE))
    const page = Math.min(currentPage, totalPages)
    const start = (page - 1) * ITEMS_PER_PAGE
    const displayList = filtered.slice(start, start + ITEMS_PER_PAGE).map(function (spot) {
      return Object.assign({}, spot, {
        originalIndex: spots.indexOf(spot),
        visited: !!visitedSet[spot.name],
        wish: !!wishSet[spot.name]
      })
    })

    const hasFilter = provinceIndex > 0 || categoryIndex > 0 || yearIndex > 0 || !!keyword || !!vf
    const counts = visit.stats(spots, state)

    this.setData({
      displayList: displayList,
      filteredCount: filtered.length,
      totalPages: totalPages,
      currentPage: page,
      hasFilter: hasFilter,
      visitedCount: counts.visitedCount,
      visitedProvinceCount: counts.visitedProvinceCount,
      wishCount: counts.wishCount,
      totalSpots: spots.length
    })
  },

  openRandom() {
    if (this._randomBusy) return
    const list = this._filteredSpots || []
    if (!list.length) {
      wx.showToast({ title: '当前筛选没有景区', icon: 'none' })
      return
    }
    const spot = list[Math.floor(Math.random() * list.length)]
    const index = app.globalData.spots.indexOf(spot)
    if (index < 0) return
    this._randomBusy = true
    this.setData({ randomPicking: true })
    if (wx.vibrateShort) {
      try { wx.vibrateShort({ type: 'light' }) } catch (e) {}
    }
    clearTimeout(this._randomTimer)
    this._randomTimer = setTimeout(() => {
      this._randomBusy = false
      this.setData({ randomPicking: false })
      wx.navigateTo({ url: '/pages/detail/detail?index=' + index })
    }, 260)
  },

  // 分页
  goPrevPage() {
    if (this.data.currentPage > 1) {
      this.setData({ currentPage: this.data.currentPage - 1 })
      this.applyFilter()
      wx.pageScrollTo({ scrollTop: 0, duration: 200 })
    }
  },

  goNextPage() {
    if (this.data.currentPage < this.data.totalPages) {
      this.setData({ currentPage: this.data.currentPage + 1 })
      this.applyFilter()
      wx.pageScrollTo({ scrollTop: 0, duration: 200 })
    }
  },

  // 导航
  goDetail(e) {
    const index = e.currentTarget.dataset.index
    wx.navigateTo({ url: '/pages/detail/detail?index=' + index })
  },

  openMap(e) {
    const index = e.currentTarget.dataset.index
    const spot = app.globalData.spots[index]
    if (!spot) return
    const cityAverages = buildCityAverages(app.globalData.spots)
    const { provinceCenters, cityCenters } = app.globalData
    const coord = getSpotLatLng(spot, cityAverages, cityCenters, provinceCenters)

    wx.openLocation({
      latitude: coord.lat,
      longitude: coord.lng,
      name: spot.name,
      scale: 12
    })
  },

  openBaike(e) {
    const index = e.currentTarget.dataset.index
    const spot = app.globalData.spots[index]
    if (!spot) return
    openBaike(spot.name, app.globalData.baikeUrls)
  }
})
