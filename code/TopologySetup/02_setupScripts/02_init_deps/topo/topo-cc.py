#!/usr/bin/python

from mininet.net import Containernet
from mininet.node import RemoteController, OVSSwitch
from mininet.cli import CLI
from mininet.link import TCLink
from mininet.log import info, setLogLevel

setLogLevel('info')
info('*** Starting Collapsed Core Topology\n')

net = Containernet(controller=lambda name: RemoteController(name,ip='172.17.0.6',port=6653),switch=OVSSwitch)

info('*** Adding controller\n')
net.addController('c0')

info('*** Adding docker containers\n')
d1 = net.addDocker('d1', ip='192.168.0.1/24', dimage="ubuntu22")
d2 = net.addDocker('d2', ip='192.168.0.2/24', dimage="ubuntu22")
d3 = net.addDocker('d3', ip='192.168.0.3/24', dimage="ubuntu22")
d4 = net.addDocker('d4', ip='192.168.0.4/24', dimage="ubuntu22")
d5 = net.addDocker('d5', ip='192.168.0.5/24', dimage="ubuntu22")

info('*** Adding switches\n')
s1 = net.addSwitch('s1',protocols='OpenFlow13')
s2 = net.addSwitch('s2',protocols='OpenFlow13')

s3 = net.addSwitch('s3',protocols='OpenFlow13')

s4 = net.addSwitch('s4',protocols='OpenFlow13')

info('*** Creating links\n')
net.addLink(d1, s1)
net.addLink(d2, s1)
net.addLink(d3, s2)
net.addLink(d4, s2)
net.addLink(d5, s4)
net.addLink(s1, s3, cls=TCLink, delay='100ms', bw=1)
net.addLink(s2, s3, cls=TCLink, delay='100ms', bw=1)
net.addLink(s3, s4, cls=TCLink, delay='100ms', bw=1)

info('*** Starting network\n')
net.start()
info('*** Testing connectivity\n')
net.ping([d1, d2, d3, d4, d5])
info('*** Running CLI\n')
CLI(net)
info('*** Stopping network')
net.stop()

