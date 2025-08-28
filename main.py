import os
from db_client import create_engine, DB
import iam

# Instantiate DB query builders
PORTER_DB_ENGINE = create_engine(os.getenv('PORTER_DB'))

PORTER_DB = DB(PORTER_DB_ENGINE)

'''
The primary assumption here is that CAPA is no longer reconciling this cluster.
Please ensure the following annotation has been added to the AWSManagedControlPlane, MachinePools and AWSManagedMachinePools:
cluster.x-k8s.io/paused: "true"
'''

def getEKSCluster():
    eks, ec2 = iam.initialiseAWSSession(projectId=9267, clusterId=5072, clusterRegion='us-east-1', PORTER_DB=PORTER_DB)
    return eks.describe_cluster(name='rudimk-aws-sdk-sandbox')

def getEKSClusterNodeGroups():
    eks, ec2 = iam.initialiseAWSSession(projectId=9267, clusterId=5072, clusterRegion='us-east-1', PORTER_DB=PORTER_DB)
    nodegroups = eks.list_nodegroups(clusterName='rudimk-aws-sdk-sandbox')['nodegroups']
    nodeGroups = []
    for nodegroup in nodegroups:
        item = eks.describe_nodegroup(clusterName='rudimk-aws-sdk-sandbox', nodegroupName=nodegroup)['nodegroup']
        nodeGroups.append(item)
    return nodeGroups
