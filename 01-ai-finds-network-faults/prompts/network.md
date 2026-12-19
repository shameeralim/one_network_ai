Network (the routers run FRR, with Cisco-style show commands):

Site A, AS 65001, OSPF area 0:
  client 10.1.1.10 -- r1 (lo 1.1.1.1) -- r2 (lo 2.2.2.2)
  r1 eth2 10.1.1.1/24 (client LAN), r1 eth1 10.0.12.1/30 -- r2 eth1 10.0.12.2/30
Core, AS 65000, OSPF area 0 between c1 and c2, iBGP between loopbacks:
  r2 eth2 10.0.2.1/30 -- c1 eth1 10.0.2.2/30 (eBGP)
  c1 (lo 10.255.0.1) eth2 10.0.100.1/30 -- c2 (lo 10.255.0.2) eth1 10.0.100.2/30
  c2 eth2 10.0.3.1/30 -- r3 eth1 10.0.3.2/30 (eBGP)
Site B, AS 65002, OSPF area 0:
  r3 (lo 3.3.3.3) eth2 10.0.34.1/30 -- r4 (lo 4.4.4.4) eth1 10.0.34.2/30
  r4 eth2 10.2.2.1/24 -- server 10.2.2.10

Each site edge router (r2, r3) advertises its site LAN to the core with BGP and redistributes BGP into OSPF.
