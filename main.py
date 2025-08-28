import os
import arrow
from db_client import create_engine, DB
import iam
import template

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

def createEKSNodeGroup(arch, labels, taints):
    eks, ec2 = iam.initialiseAWSSession(projectId=9267, clusterId=5072, clusterRegion='us-east-1', PORTER_DB=PORTER_DB)
    cluster = eks.describe_cluster(name='rudimk-aws-sdk-sandbox')['cluster']
    nodeUserData = template.generate_nodeadm_mime_userdata_base64(cluster_name=cluster['name'], api_server_endpoint=cluster['endpoint'], certificate_authority=cluster['certificateAuthority']['data'], service_cidr=cluster['kubernetesNetworkConfig']['serviceIpv4Cidr'], labels={"porter.run/workload-kind": "al2023-automated-test"}, taints=[{"key": "porter.run/workload-kind", "value": "al2023-automated-test", "effect": "NoSchedule"}])
    # Retrieve the latest AL2023 AMI for the current cluster version and architecture
    # For GPU nodes with Nvidia chips, we'll handle that a tad bit separately soon
    imageQuery = ""
    if arch == 'amd64':
        imageQuery = f"amazon-eks-node-al2023-x86_64-standard-{cluster['version']}-*"
    if arch == 'arm64':
        imageQuery = f"amazon-eks-node-al2023-arm64-standard-{cluster['version']}-*"
    availableEKSImages = ec2.describe_images(Filters=[{'Name': 'name', 'Values': [imageQuery]}])
    # We'll now sort through the list of images to grab the latest
    amiId = sorted(availableEKSImages['Images'], key=lambda d: arrow.get(d['CreationDate']), reverse=True)[0]['ImageId']
    # Let's retrieve a list of private subnets and security groups we'll need for the launch template
    privateSubnets = [subnet['SubnetId'] for subnet in ec2.describe_subnets(Filters=[{'Name': 'tag-key', 'Values': ['kubernetes.io/role/internal-elb']}, {'Name': 'vpc-id', 'Values': [cluster['resourcesVpcConfig']['vpcId']]}])['Subnets']]
    securityGroups = [cluster['resourcesVpcConfig']['clusterSecurityGroupId'], cluster['resourcesVpcConfig']['securityGroupIds'][0]]
    print(securityGroups)
    # Looks like we got all we need - let's make the launch template now.
    launchTemplate = ec2.create_launch_template(
        LaunchTemplateName=f"{cluster['name']}-al2023-automated-test",
        LaunchTemplateData={
            'BlockDeviceMappings': [
                {
                    'DeviceName': '/dev/xvda',
                    'Ebs': {
                        'Encrypted': False,
                        'DeleteOnTermination': True,
                        'Iops': 3000,
                        'VolumeSize': 50,
                        'VolumeType': 'gp3',
                        'Throughput': 125,

                    }
                }
            ],
            'NetworkInterfaces': [
                    {
                        'Groups': securityGroups,
                        'DeviceIndex': 0
                    }
            ],
            'ImageId': amiId,
            'InstanceType': 't3.medium',
            'UserData': nodeUserData,
            'MetadataOptions': {
                'HttpTokens': 'required',
                'HttpPutResponseHopLimit': 2,
                'HttpEndpoint': 'enabled',
                'InstanceMetadataTags': 'enabled'
            },
        }
    )
    # Now that the launch template's created, let's create a managed nodegroup on the cluster
    nodegroup = eks.create_nodegroup(
        clusterName=cluster['name'],
        nodegroupName=f"{cluster['name']}-al2023-automated-test",
        subnets=privateSubnets,
        scalingConfig={
            'minSize': 1,
            'maxSize': 1,
            'desiredSize': 1
        },
        nodeRole='arn:aws:iam::711387114392:role/porter-node-manager',
        labels=labels,
        taints=[{'key': taints[0]['key'], 'value': taints[0]['value'], 'effect': 'NO_SCHEDULE'}],
        launchTemplate={
            'name': f"{cluster['name']}-al2023-automated-test"
        }
    )
    return launchTemplate, nodegroup

    
