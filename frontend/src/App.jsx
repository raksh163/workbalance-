import { useState, useEffect } from 'react'

function App() {
  const [employees, setEmployees] = useState([])
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    fetch('/api/manager/workload/', {
      credentials: 'include',
      headers: { Accept: 'application/json' }
    })
      .then(res => {
        if (!res.ok) {
          throw new Error(`HTTP ${res.status}`)
        }
        return res.json()
      })
      .then(setEmployees)
      .catch(err => setError(err.message))
      .finally(() => setLoading(false))
  }, [])

  return (
    <div style={{ padding: '30px' }}>
      <h1>WorkBalance - Team Workload</h1>

      {loading && <p>Loading...</p>}
      {error && <p>{error}</p>}

      {employees.map(emp => (
        <div key={emp.employee_id}
          style={{
            border: '1px solid gray',
            padding: '20px',
            marginBottom: '15px',
            borderRadius: '10px'
          }}>
          <h2>{emp.name}</h2>
          <p>Active Points: {emp.active_points}</p>
          <p>Capacity: {emp.capacity_pts}</p>
          <p>Remaining: {emp.remaining_points}</p>
          <p>Workload: {emp.workload_pct}%</p>
          <progress value={emp.workload_pct} max="100" />
        </div>
      ))}
    </div>
  )
}

export default App