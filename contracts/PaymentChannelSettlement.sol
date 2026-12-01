// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

contract PaymentChannelSettlement {
    struct Channel {
        address partyA;
        address partyB;
        uint256 totalDeposit;
        uint256 nonce;
        bool settled;
        bool exists;
    }

    mapping(bytes32 => Channel) public channels;

    event ChannelOpened(bytes32 indexed channelId, address indexed partyA, address indexed partyB, uint256 totalDeposit);
    event ChannelSettled(bytes32 indexed channelId, uint256 nonce, uint256 balanceA, uint256 balanceB);

    function openChannel(bytes32 channelId, address partyB) external payable {
        require(!channels[channelId].exists, "Channel already exists");
        require(partyB != address(0) && partyB != msg.sender, "Invalid partyB");
        require(msg.value > 0, "Deposit must be > 0");

        channels[channelId] = Channel({
            partyA: msg.sender,
            partyB: partyB,
            totalDeposit: msg.value,
            nonce: 0,
            settled: false,
            exists: true
        });

        emit ChannelOpened(channelId, msg.sender, partyB, msg.value);
    }

    function getStateHash(
        bytes32 channelId,
        uint256 nonce,
        uint256 balanceA,
        uint256 balanceB
    ) public pure returns (bytes32) {
        return keccak256(abi.encodePacked(channelId, nonce, balanceA, balanceB));
    }

    function getEthSignedMessageHash(bytes32 stateHash) public pure returns (bytes32) {
        return keccak256(abi.encodePacked("\x19Ethereum Signed Message:\n32", stateHash));
    }

    function recoverSigner(bytes32 ethSignedHash, bytes memory sig) public pure returns (address) {
        require(sig.length == 65, "Invalid ECDSA signature length");

        bytes32 r;
        bytes32 s;
        uint8 v;

        assembly {
            r := mload(add(sig, 32))
            s := mload(add(sig, 64))
            v := byte(0, mload(add(sig, 96)))
        }

        if (v < 27) {
            v += 27;
        }
        require(v == 27 || v == 28, "Invalid v value");

        address signer = ecrecover(ethSignedHash, v, r, s);
        require(signer != address(0), "Invalid recovered signer");
        return signer;
    }

    function settleChannel(
        bytes32 channelId,
        uint256 nonce,
        uint256 balanceA,
        uint256 balanceB,
        bytes memory sigA,
        bytes memory sigB
    ) external {
        Channel storage ch = channels[channelId];
        require(ch.exists, "Channel does not exist");
        require(!ch.settled, "Channel already settled");
        require(nonce > ch.nonce, "Nonce must be strictly greater");
        require(balanceA + balanceB == ch.totalDeposit, "Balance sum mismatch");

        bytes32 stateHash = getStateHash(channelId, nonce, balanceA, balanceB);
        bytes32 ethHash = getEthSignedMessageHash(stateHash);

        address recoveredA = recoverSigner(ethHash, sigA);
        address recoveredB = recoverSigner(ethHash, sigB);

        require(recoveredA == ch.partyA, "Invalid signature from Party A");
        require(recoveredB == ch.partyB, "Invalid signature from Party B");

        ch.nonce = nonce;
        ch.settled = true;

        (bool okA, ) = payable(ch.partyA).call{value: balanceA}("");
        require(okA, "Transfer to Party A failed");

        (bool okB, ) = payable(ch.partyB).call{value: balanceB}("");
        require(okB, "Transfer to Party B failed");

        emit ChannelSettled(channelId, nonce, balanceA, balanceB);
    }
}