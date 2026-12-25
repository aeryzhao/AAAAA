// 我的足迹：去过 / 想去，仅保存在本机（与网页端 localStorage 同名 key）
const VISITED_KEY = 'a5a-visited-v1'
const WISH_KEY = 'a5a-wish-v1'

function normalize(list) {
  return Array.isArray(list) ? list.filter(function (name) { return typeof name === 'string' }) : []
}

function load() {
  var visited = []
  var wish = []
  try {
    visited = normalize(wx.getStorageSync(VISITED_KEY))
    wish = normalize(wx.getStorageSync(WISH_KEY))
  } catch (e) {}
  return { visited: visited, wish: wish }
}

function save(state) {
  try {
    wx.setStorageSync(VISITED_KEY, state.visited)
    wx.setStorageSync(WISH_KEY, state.wish)
    return true
  } catch (e) {
    wx.showToast({ title: '保存失败，请检查存储空间', icon: 'none' })
    return false
  }
}

function has(state, name, kind) {
  if (!state || !name) return false
  return (kind === 'wish' ? state.wish : state.visited).indexOf(name) >= 0
}

function toggle(state, name, kind) {
  if (!state || !name || (kind !== 'visited' && kind !== 'wish')) return state
  var otherKind = kind === 'visited' ? 'wish' : 'visited'
  if (state[kind].indexOf(name) >= 0) {
    state[kind] = state[kind].filter(function (n) { return n !== name })
  } else {
    state[kind] = state[kind].concat(name)
    state[otherKind] = state[otherKind].filter(function (n) { return n !== name })
  }
  save(state)
  return state
}

function stats(spots, state) {
  var visitedSet = {}
  var wishSet = {}
  ;(state.visited || []).forEach(function (n) { visitedSet[n] = true })
  ;(state.wish || []).forEach(function (n) { wishSet[n] = true })
  var visitedCount = 0
  var wishCount = 0
  var provinces = {}
  ;(spots || []).forEach(function (spot) {
    if (visitedSet[spot.name]) {
      visitedCount += 1
      provinces[spot.province] = true
    }
    if (wishSet[spot.name]) wishCount += 1
  })
  return {
    visitedCount: visitedCount,
    wishCount: wishCount,
    visitedProvinceCount: Object.keys(provinces).length
  }
}

module.exports = { load: load, save: save, has: has, toggle: toggle, stats: stats }
