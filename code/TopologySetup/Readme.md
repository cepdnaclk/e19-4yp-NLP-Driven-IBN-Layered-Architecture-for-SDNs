## 1. If deploying on a new machine, first run
``` bash
sudo chmod +x ./bootstrap-machine/run.sh
./bootstrap-machine/run.sh
 ```

## 2. If deploying an existing topology
``` bash
make # choose topo from existing list when prompted
make traffic # run after topo is up and running with previous command
```
 
## 3. If deploying a new topology
i. Create a new topology folder in ./config/ with a suitable name with unique number prefix(4_,5_, etc...) and copy files from existing topology folder

ii. Rename topo file with prefix topo (`topo<desired-suffix>.py`) and edit it to create the desired topology

iii. Edit clienHostConfig.yaml and serverHostConfig.yaml to define servers and clients for the topology. (If adding a new service/traffic type, first add it to ./common/qosProfile.yaml)

iv. Continue with steps in 2