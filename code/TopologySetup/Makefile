init:
	cd ./02_setupScripts && bash init_all.sh

traffic:
	cd ./03_trafficGenScripts/continuous && bash run_scheduler.sh

clean:
	cd ./02_setupScripts/01_init_setup && bash cleanup.sh

.PHONY: init traffic clean
