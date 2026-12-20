import { defineConfig } from "vite"
import react from "@vitejs/plugin-react"

// Keep the editor and API on one origin during development, as in the packaged app.
export default defineConfig({
  plugins: [react()],
  base: "/studio/",
  server: {
    host: "127.0.0.1",
    proxy: { "^/(api/|media/|web/|\\?|$)": "http://127.0.0.1:8765" },
  },
})
