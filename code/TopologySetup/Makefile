init:
	cd ./deploy && bash init_all.sh

traffic:
	cd ./traffic/continuous && bash run_scheduler.sh

traffic-stop:
	cd ./traffic && bash stop_schedulers.sh

clean:
	cd ./deploy/01_init_setup && bash cleanup.sh

clean-logs:
	find . -name '*.log' -type f -delete
	find . -name '.cleanup-logs' -type d -exec rm -rf {} +

clean-logs-all:
	find . -name '*.log' -type f -delete
	find . -name '.cleanup-logs' -type d -exec rm -rf {} +
	find . -name '.startup-logs' -type d -exec rm -rf {} +

.PHONY: init traffic traffic-stop clean clean-logs clean-logs-all
