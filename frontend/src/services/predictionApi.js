import axiosClient from './axiosClient'

export function predictCustomer(customerInput) {
  return axiosClient.post('/predict', customerInput)
}
