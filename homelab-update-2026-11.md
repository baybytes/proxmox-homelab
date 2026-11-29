# Homelab Updates — November 2026

## 🚀 Milestones

- **Home Assistant deployed:** Home Assistant OS installed as a dedicated Proxmox VM.
- **Zigbee integration:** ZHA configured with a Zigbee coordinator.
- **First Zigbee device:** Smart plug paired successfully.
- **Energy monitoring:** Added power measurement for the balcony PV inverter.
- **Homarr integration:** Home Assistant added to the central dashboard.
- **Custom health dashboard:** Python-based monitoring dashboard deployed on the Proxmox host and embedded in Homarr.
- **System monitoring:** Netdata API integrated for system and hardware metrics.

## 🔧 Improvements

- Custom health dashboard managed by a dedicated `systemd` service.
- Monitoring of CPU temperature, disk health, storage usage and system metrics.
- Centralized overview of homelab services through Homarr.
- Foundation for Home Assistant-based energy monitoring and automation.

## 🛠️ Troubleshooting

| Issue | Investigation / Resolution |
|---|---|
| Home Assistant VM startup / virtualization | Verified virtualization support and enabled SVM in BIOS. |
| Zigbee pairing | Configured ZHA with the coordinator; successfully paired the first device. |
| Dashboard integration | Hosted the custom dashboard on the Proxmox host and embedded it in Homarr. |
| Monitoring data | Connected the dashboard to the local Netdata API. |

## 📌 Next Steps

- Automated backups for Proxmox and hosted services
- Expand Zigbee devices and sensors
- Energy monitoring and PV dashboard
- Refine monitoring and dashboard layout
- Review Pi-hole configuration and performance
