import axiosClient from './axiosClient'

export function getShapExplanation(customerInput) {
  return axiosClient.post('/explain', customerInput)
}
