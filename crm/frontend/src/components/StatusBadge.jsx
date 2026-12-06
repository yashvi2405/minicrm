const statusNames = {
  NEW: "New",
  CONTACTED: "Contacted",
  INTERESTED: "Interested",
  CONVERTED: "Converted",
  LOST: "Lost",
  PENDING: "Pending",
  COMPLETED: "Completed",
  CANCELLED: "Cancelled",
};

export default function StatusBadge({ status }) {
  return <span className={`status-badge status-${status}`}>{statusNames[status] || status}</span>;
}
