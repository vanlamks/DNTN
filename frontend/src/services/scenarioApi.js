import axiosClient from './axiosClient'

// base: 23 trường đầu vào; scenarios: [{name, overrides, adjust}]; sweep: {variable, values}
export function runScenarios(base, scenarios, sweep, applicantContext) {
  return axiosClient.post('/scenario', { base, scenarios, sweep: sweep || null, applicant_context: applicantContext || null })
}
