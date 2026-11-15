import axiosClient from './axiosClient'

export function getSegments() {
  return axiosClient.get('/segments')
}
