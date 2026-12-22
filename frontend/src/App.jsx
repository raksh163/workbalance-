
import React, { useEffect, useState } from "react";

export default function App() {
    const [employees, setEmployees] = useState([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");

    const colors = {
        underutilized: "#7DD3FC",
        balanced: "#6EE7B7",
        near_capacity: "#FCD34D",
        overloaded: "#FFB4AB"
    };

    useEffect(() => {
        fetch("/api/manager/workload/", {
            credentials: "include",
            headers: {
                Accept: "application/json"
            }
        })
            .then(response => {
                if (!response.ok) {
                    throw new Error("Unable to fetch workload data");
                }
                return response.json();
            })
            .then(data => setEmployees(data))
            .catch(error => setError(error.message))
            .finally(() => setLoading(false));
    }, []);

    if (loading) return <p>Loading workload data...</p>;
    if (error) return <p role="alert">{error}</p>;

    return (
        <div className="flex flex-col gap-gutter-md">

            <div className="flex items-center justify-between">
                <h2 className="font-headline text-title-lg">
                    Team capacity overview
                </h2>
                <span className="text-body-sm text-dark-on-surface-variant">
                    Live workload data
                </span>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-gutter-md">

                {employees.length === 0 && (
                    <p>No active employees found.</p>
                )}

                {employees.map(employee => (
                    <div
                        key={employee.employee_id}
                        className="p-3 rounded border border-dark-outline-variant flex flex-col gap-2"
                    >
                        <div className="flex items-center justify-between gap-2">
                            <span className="font-label text-label-md">
                                {employee.name}
                            </span>

                            <span style={{
                                color: colors[employee.band_key] || "#FFFFFF",
                                fontSize: "12px"
                            }}>
                                {employee.workload_pct}% · {employee.band_label}
                            </span>
                        </div>

                        <div className="w-full h-2 rounded-full bg-dark-surface-container overflow-hidden">
                            <div
                                className="h-full rounded-full"
                                style={{
                                    width: `${Math.max(0, Math.min(employee.workload_pct, 100))}%`,
                                    backgroundColor: colors[employee.band_key] || "#FFFFFF"
                                }}
                            />
                        </div>

                        <span className="font-mono text-mono-md text-dark-on-surface-variant">
                            {employee.active_points} / {employee.capacity_pts} pts active
                        </span>

                        <span className="text-body-sm text-dark-on-surface-variant">
                            {employee.remaining_points} pts remaining
                        </span>
                    </div>
                ))}
            </div>
        </div>
    );
}
