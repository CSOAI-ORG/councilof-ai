// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;
// Disposable test fixture, no public deployment.
contract Test {
 event Settled(address indexed from,address indexed to,bytes32 indexed nonce,uint256 value);
 event Refunded(address indexed from,address indexed to,bytes32 indexed nonce,uint256 value);
 mapping(address=>uint) public balanceOf;
 mapping(address=>mapping(bytes32=>bool)) public used;
 mapping(bytes32=>bool) public refunded;
 mapping(bytes32=>bytes32) public payments;
 function refund(address from, uint256 value,bytes32 nonce) external {
  bytes32 id=keccak256(abi.encode(from,nonce));
  require(payments[id]==keccak256(abi.encode(msg.sender,value)) && !refunded[id]);
  refunded[id]=true;balanceOf[msg.sender]-=value;balanceOf[from]+=value;emit Refunded(from,msg.sender,nonce,value);
 }
 constructor(address payer) {balanceOf[payer]=100;}
 function transferWithAuthorization(address from,address to,uint256 value,uint256 validAfter,uint256 validBefore,bytes32 nonce,uint8 v,bytes32 r,bytes32 s) external {
  require(block.timestamp>validAfter && block.timestamp<validBefore && !used[from][nonce]);
  bytes32 domain=keccak256(abi.encode(keccak256("EIP712Domain(string name,string version,uint256 chainId,address verifyingContract)"),keccak256("TEST"),keccak256("2"),block.chainid,address(this)));
  bytes32 msgHash=keccak256(abi.encode(keccak256("TransferWithAuthorization(address from,address to,uint256 value,uint256 validAfter,uint256 validBefore,bytes32 nonce)"),from,to,value,validAfter,validBefore,nonce));
  require(from!=address(0) && ecrecover(keccak256(abi.encodePacked(hex"1901",domain,msgHash)),v,r,s)==from);
  used[from][nonce]=true;payments[keccak256(abi.encode(from,nonce))]=keccak256(abi.encode(to,value));balanceOf[from]-=value;balanceOf[to]+=value;emit Settled(from,to,nonce,value);
 }
}

