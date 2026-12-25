# MCP and Jotform integration

The application exposes a read-only tool manifest for optional MCP integration. A full MCP server is not started automatically; it requires an explicitly configured local transport and client allowlist. Destructive tools are not exposed through MCP in 0.51.0.

Jotform is an optional external customer portal, not a desktop runtime dependency. ACID FLASH can export sanitized HTML/CSV reports for authorized upload to a Jotform app. API credentials are not bundled, and no Jotform account or app is created automatically.

A sanitized customer-portal JSON export is available from Device Intelligence. It masks the serial and allowlists general device-health facts; the operator must still review the report before uploading it to any third-party service.
