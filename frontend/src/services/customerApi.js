import axiosClient from './axiosClient'

export function getCustomerSchema() {
  return axiosClient.get('/customers/schema')
}

export function lookupCustomer(field, value) {
  return axiosClient.get('/customers/lookup', { params: { field, value } })
}

export function getMyProfile() {
  return axiosClient.get('/customers/me')
}

export function updateMyProfile(data) {
  return axiosClient.put('/customers/me', data)
}
