import { StrictMode } from "react"
import { createRoot } from "react-dom/client"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { Studio } from "./Studio"
import "./studio.css"

const client = new QueryClient({
  defaultOptions: {
    // The loopback service is reachable even with no external connection.
    queries: { networkMode: "always", retry: 1, staleTime: 1500 },
    mutations: { networkMode: "always", retry: false },
  },
})

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={client}><Studio /></QueryClientProvider>
  </StrictMode>,
)
