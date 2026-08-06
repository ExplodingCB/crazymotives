package com.crazymotives.utility;

import com.mojang.serialization.MapCodec;
import net.minecraft.core.BlockPos;
import net.minecraft.world.item.context.BlockPlaceContext;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.BaseEntityBlock;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.RenderShape;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.entity.BlockEntityTicker;
import net.minecraft.world.level.block.entity.BlockEntityType;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.StateDefinition;
import net.minecraft.world.level.block.state.properties.BlockStateProperties;
import net.minecraft.world.level.block.state.properties.BooleanProperty;
import net.minecraft.world.level.redstone.Orientation;
import org.jspecify.annotations.Nullable;

/**
 * A redstone-driven chunk loader.
 *
 * <p><b>The tower only runs while it is redstone powered.</b> A lever, a
 * redstone block or any signal next to it switches it on; cutting the signal
 * switches it off and immediately drops every chunk ticket it held. That is a
 * deliberate choice: an always-on chunk loader that a player can place by
 * accident is a server hazard, and "off means off" gives an unambiguous
 * release path we can test.
 *
 * <p>While powered it keeps a 5&times;5 chunk square around itself at
 * <em>entity ticking</em> level, so minecarts really move through it.
 *
 * <p>Tickets are dropped when: the block is broken, the block loses power, its
 * chunk unloads, the world unloads, or the server stops. They are also
 * non-persistent, so a crash cannot leave anything behind, and
 * {@link SignalTowerTickets#audit} sweeps up anything that slips through.
 */
public class SignalTowerBlock extends BaseEntityBlock {

	public static final MapCodec<SignalTowerBlock> CODEC = simpleCodec(SignalTowerBlock::new);

	/** True while a redstone signal reaches the tower; only then does it load chunks. */
	public static final BooleanProperty POWERED = BlockStateProperties.POWERED;

	public SignalTowerBlock(Properties properties) {
		super(properties);
		this.registerDefaultState(this.stateDefinition.any().setValue(POWERED, Boolean.FALSE));
	}

	/** @return whether a tower in this state should be holding chunk tickets. */
	public static boolean isRunning(BlockState state) {
		return state.getBlock() instanceof SignalTowerBlock && state.getValue(POWERED);
	}

	@Override
	protected MapCodec<? extends BaseEntityBlock> codec() {
		return CODEC;
	}

	@Override
	protected void createBlockStateDefinition(StateDefinition.Builder<Block, BlockState> builder) {
		builder.add(POWERED);
	}

	@Override
	public BlockState getStateForPlacement(BlockPlaceContext context) {
		return this.defaultBlockState()
				.setValue(POWERED, context.getLevel().hasNeighborSignal(context.getClickedPos()));
	}

	@Override
	protected void onPlace(BlockState state, Level level, BlockPos pos, BlockState oldState, boolean movedByPiston) {
		super.onPlace(state, level, pos, oldState, movedByPiston);
		syncPower(state, level, pos);
	}

	@Override
	protected void neighborChanged(BlockState state, Level level, BlockPos pos, Block block,
			@Nullable Orientation orientation, boolean movedByPiston) {
		syncPower(state, level, pos);
	}

	private static void syncPower(BlockState state, Level level, BlockPos pos) {
		if (level.isClientSide()) {
			return;
		}
		boolean signal = level.hasNeighborSignal(pos);
		if (state.getValue(POWERED) != signal) {
			level.setBlock(pos, state.setValue(POWERED, signal), Block.UPDATE_ALL);
		}
	}

	@Override
	public BlockEntity newBlockEntity(BlockPos pos, BlockState state) {
		return new SignalTowerBlockEntity(pos, state);
	}

	@Override
	@SuppressWarnings("unchecked")
	public <T extends BlockEntity> @Nullable BlockEntityTicker<T> getTicker(Level level, BlockState state,
			BlockEntityType<T> type) {
		if (level.isClientSide() || type != ModUtility.SIGNAL_TOWER_BLOCK_ENTITY) {
			return null;
		}
		return (BlockEntityTicker<T>) (BlockEntityTicker<SignalTowerBlockEntity>) SignalTowerBlockEntity::serverTick;
	}

	@Override
	protected RenderShape getRenderShape(BlockState state) {
		return RenderShape.MODEL;
	}
}
